//! Everything the Rust codecs share: the command line, the timed loop, and the
//! list of settings. A codec writes only [`Codec`] and [`settings!`].

mod settings;

pub use settings::{NoSettings, Setting, Settings, Value, parse_choice};

use anyhow::{Context, Result};
use clap::Parser;
use std::fs;
use std::path::{Path, PathBuf};

#[cfg(feature = "mimalloc")]
#[global_allocator]
static GLOBAL: mimalloc::MiMalloc = mimalloc::MiMalloc;

/// How many threads a codec may use. `--threads 0` means one per core.
#[derive(Clone, Copy, Debug)]
pub struct Threads(std::num::NonZeroUsize);

impl Threads {
    fn from_argument(count: usize) -> Result<Self> {
        Ok(Self(match std::num::NonZeroUsize::new(count) {
            Some(count) => count,
            None => std::thread::available_parallelism()?,
        }))
    }

    pub fn count(self) -> usize {
        self.0.get()
    }

    pub fn non_zero(self) -> std::num::NonZeroUsize {
        self.0
    }
}

/// One encoder or decoder. The value holds the loaded input.
pub trait Codec: Sized {
    type Settings: Settings;

    /// Read the input and check the settings. Not repeated.
    fn prepare(input: &Path, settings: Self::Settings, threads: Threads) -> Result<Self>;

    /// Encode or decode once, and return the whole output file.
    fn run(&mut self) -> Result<Vec<u8>>;
}

#[derive(Parser, Debug)]
#[command(version)]
struct Args {
    #[arg(long)]
    input: PathBuf,

    #[arg(long)]
    output: PathBuf,

    /// A codec setting as `key=value`. Repeatable. Unknown names and values that
    /// do not fit are errors. A setting that is not given keeps the library's default.
    #[arg(long = "param", value_name = "KEY=VALUE")]
    params: Vec<String>,

    #[arg(long, default_value_t = 10)]
    iterations: u32,

    #[arg(long, default_value_t = 2)]
    warmup: u32,

    #[arg(long, default_value_t = 0)]
    threads: usize,

    /// Do not write the output, only checksum it.
    #[arg(long)]
    discard: bool,
}

/// The program of every codec. `--describe` prints its settings as JSON.
pub fn main<C: Codec>() -> Result<()> {
    if std::env::args().nth(1).as_deref() == Some("--describe") {
        println!("{}", settings::describe::<C::Settings>());
        return Ok(());
    }
    let args = Args::parse();
    let settings = settings::from_arguments::<C::Settings>(&args.params)?;
    if args.threads > 0 {
        // SAFETY: no other thread exists yet.
        unsafe {
            std::env::set_var("RAYON_NUM_THREADS", args.threads.to_string());
            std::env::set_var("OMP_NUM_THREADS", args.threads.to_string());
        }
    }
    let threads = Threads::from_argument(args.threads)?;
    let mut codec = C::prepare(&args.input, settings, threads).context("cannot prepare")?;

    for _ in 0..args.warmup {
        codec.run().context("a warm-up pass failed")?;
    }
    for _ in 0..args.iterations {
        let output = codec.run().context("a pass failed")?;
        if args.discard {
            // Reading the output keeps the compiler from skipping the work.
            std::hint::black_box(crc32fast::hash(&output));
        } else if !output.is_empty() {
            fs::write(&args.output, &output).context("cannot write the output")?;
        }
    }
    Ok(())
}

/// A photo as 8-bit RGB, one row after the other.
pub struct Rgb {
    pub width: u32,
    pub height: u32,
    pub pixels: Vec<u8>,
}

/// Read a binary PPM.
pub fn read_ppm(path: &Path) -> Result<Rgb> {
    let file = fs::read(path).with_context(|| format!("cannot read {}", path.display()))?;
    let image = image::load_from_memory_with_format(&file, image::ImageFormat::Pnm)
        .context("not a PPM image")?;
    let rgb = image.to_rgb8();
    Ok(Rgb {
        width: rgb.width(),
        height: rgb.height(),
        pixels: rgb.into_vec(),
    })
}

/// Read an encoded file.
pub fn read_file(path: &Path) -> Result<Vec<u8>> {
    fs::read(path).with_context(|| format!("cannot read {}", path.display()))
}

/// 8-bit RGB as a binary PPM.
pub fn write_ppm(width: u32, height: u32, pixels: &[u8]) -> Result<Vec<u8>> {
    let expected = width as usize * height as usize * 3;
    anyhow::ensure!(
        pixels.len() == expected,
        "{width}x{height} RGB needs {expected} bytes, got {}",
        pixels.len()
    );
    let mut output = format!("P6\n{width} {height}\n255\n").into_bytes();
    output.reserve_exact(pixels.len());
    output.extend_from_slice(pixels);
    Ok(output)
}
