//! Settings of a codec, declared once in the adapter with [`settings!`].

use anyhow::{Result, bail};
use std::ops::RangeInclusive;

/// What `--describe` says about one setting.
#[derive(Clone, Debug, PartialEq)]
pub struct Setting {
    pub name: &'static str,
    /// `int`, `float`, `bool` or `choice`.
    pub kind: &'static str,
    pub min: Option<f64>,
    pub max: Option<f64>,
    pub choices: Vec<&'static str>,
    /// The library's names for it, as in `upstream.lock`.
    pub upstream: &'static str,
}

/// Implemented by [`settings!`].
pub trait Settings: Default {
    fn list() -> Vec<Setting>;
    fn set(&mut self, name: &str, value: &str) -> Result<()>;
}

/// For a codec without any.
#[derive(Default)]
pub struct NoSettings;

impl Settings for NoSettings {
    fn list() -> Vec<Setting> {
        Vec::new()
    }

    fn set(&mut self, name: &str, _value: &str) -> Result<()> {
        bail!("there is no setting called {name}; this codec has none")
    }
}

/// A type that a setting can have.
pub trait Value: Sized + PartialOrd + Copy {
    const KIND: &'static str;
    fn parse(text: &str) -> Option<Self>;
    fn number(self) -> Option<f64>;

    fn checked(name: &str, text: &str, range: Option<RangeInclusive<Self>>) -> Result<Self> {
        let Some(value) = Self::parse(text) else {
            bail!("{name}={text} is not a valid {}", Self::KIND);
        };
        if let Some(range) = range
            && !range.contains(&value)
        {
            let ends = (range.start().number(), range.end().number());
            if let (Some(low), Some(high)) = ends {
                bail!("{name}={text} is outside {low} to {high}");
            }
        }
        Ok(value)
    }
}

macro_rules! numbers {
    ($kind:literal: $($type:ty)*) => {$(
        impl Value for $type {
            const KIND: &'static str = $kind;
            fn parse(text: &str) -> Option<Self> {
                text.parse().ok()
            }
            #[allow(clippy::cast_lossless, clippy::cast_precision_loss)]
            fn number(self) -> Option<f64> {
                Some(self as f64)
            }
        }
    )*};
}
numbers!("int": u8 u16 u32 u64 usize i8 i16 i32);

impl Value for f32 {
    const KIND: &'static str = "float";
    fn parse(text: &str) -> Option<Self> {
        text.parse().ok().filter(|value: &Self| value.is_finite())
    }
    /// 0.1, not 0.10000000149.
    fn number(self) -> Option<f64> {
        self.to_string().parse().ok()
    }
}

impl Value for bool {
    const KIND: &'static str = "bool";
    fn parse(text: &str) -> Option<Self> {
        text.parse().ok()
    }
    fn number(self) -> Option<f64> {
        None
    }
}

/// The value that goes with a word.
pub fn parse_choice<T>(name: &str, text: &str, choices: Vec<(&str, T)>) -> Result<T> {
    let words: Vec<_> = choices.iter().map(|(word, _)| (*word).to_owned()).collect();
    match choices.into_iter().find(|(word, _)| *word == text) {
        Some((_, value)) => Ok(value),
        None => bail!("{name}={text} is not one of {}", words.join(", ")),
    }
}

/// Declares `struct Settings`, with an `Option` per setting: `None` keeps the
/// library's own default. Each line names the upstream setting it controls, so
/// `upstream-lock` can tell what a new library version affects.
///
/// ```
/// #[derive(Clone, Copy, Debug)]
/// enum Chroma { Half, Full }
/// benchmark_harness::settings! {
///     quality: f32, "upstream:Config::with_quality", 0.0..=100.0;
///     sharp: bool, "upstream:Config::with_sharp";
///     chroma: Chroma, "upstream:Config::with_chroma",
///         {"420" => Chroma::Half, "444" => Chroma::Full};
/// }
/// ```
#[macro_export]
macro_rules! settings {
    ($($name:ident: $type:ty, $upstream:literal $(, $limits:tt $(..= $end:tt)?)?;)*) => {
        #[derive(Default)]
        struct Settings {
            $($name: Option<$type>,)*
        }

        impl $crate::Settings for Settings {
            fn list() -> Vec<$crate::Setting> {
                vec![$($crate::settings!(@list $name $type, $upstream $(, $limits $(..= $end)?)?)),*]
            }

            fn set(&mut self, name: &str, value: &str) -> anyhow::Result<()> {
                match name {
                    $(stringify!($name) => {
                        self.$name = Some(
                            $crate::settings!(@parse $name $type, value $(, $limits $(..= $end)?)?),
                        );
                    })*
                    _ => anyhow::bail!("there is no setting called {name}"),
                }
                Ok(())
            }
        }
    };

    (@list $name:ident $type:ty, $upstream:literal) => {
        $crate::settings!(@setting $name, <$type as $crate::Value>::KIND, $upstream, None, None, vec![])
    };
    (@list $name:ident $type:ty, $upstream:literal, {$($word:literal => $value:expr),* $(,)?}) => {
        $crate::settings!(@setting $name, "choice", $upstream, None, None, vec![$($word),*])
    };
    (@list $name:ident $type:ty, $upstream:literal, $low:tt ..= $high:tt) => {{
        let (low, high): ($type, $type) = ($low, $high);
        $crate::settings!(@setting $name, <$type as $crate::Value>::KIND, $upstream,
            $crate::Value::number(low), $crate::Value::number(high), vec![])
    }};
    (@setting $name:ident, $kind:expr, $upstream:literal, $min:expr, $max:expr, $choices:expr) => {
        $crate::Setting {
            name: stringify!($name),
            kind: $kind,
            min: $min,
            max: $max,
            choices: $choices,
            upstream: $upstream,
        }
    };

    (@parse $name:ident $type:ty, $text:ident) => {
        <$type as $crate::Value>::checked(stringify!($name), $text, None)?
    };
    (@parse $name:ident $type:ty, $text:ident, {$($word:literal => $value:expr),* $(,)?}) => {
        $crate::parse_choice(stringify!($name), $text, vec![$(($word, $value)),*])?
    };
    (@parse $name:ident $type:ty, $text:ident, $low:tt ..= $high:tt) => {
        <$type as $crate::Value>::checked(stringify!($name), $text, Some($low..=$high))?
    };
}

/// Calls a builder method for each setting that is given:
/// `apply!(encoder, settings: effort => with_effort, threads => with_threads)`.
#[macro_export]
macro_rules! apply {
    ($builder:ident, $settings:ident: $($name:ident => $method:ident),* $(,)?) => {
        $(let $builder = match $settings.$name {
            Some(value) => $builder.$method(value),
            None => $builder,
        };)*
    };
}

/// Sets a public field for each setting that is given:
/// `assign!(config, settings: quality, method => effort)`.
#[macro_export]
macro_rules! assign {
    ($config:ident, $settings:ident: $($name:ident $(=> $field:ident)?),* $(,)?) => {
        $(if let Some(value) = $settings.$name {
            $crate::assign!(@field $config $name $($field)?) = value.into();
        })*
    };
    (@field $config:ident $name:ident) => { $config.$name };
    (@field $config:ident $name:ident $field:ident) => { $config.$field };
}

pub(crate) fn from_arguments<S: Settings>(arguments: &[String]) -> Result<S> {
    let mut settings = S::default();
    let mut seen = Vec::new();
    for argument in arguments {
        let Some((name, value)) = argument.split_once('=') else {
            bail!("expected --param key=value, got {argument}");
        };
        if seen.contains(&name) {
            bail!("{name} is given twice");
        }
        settings.set(name, value)?;
        seen.push(name);
    }
    Ok(settings)
}

/// Part of the contract with bench_lib/catalog/describe.py; keep the version there in step.
const CONTRACT: u32 = 1;

pub(crate) fn describe<S: Settings>() -> String {
    let settings: Vec<_> = S::list()
        .into_iter()
        .map(|s| {
            serde_json::json!({
                "name": s.name, "kind": s.kind, "min": s.min, "max": s.max,
                "choices": s.choices,
                "upstream": s.upstream
                    .split_whitespace()
                    .map(|name| name.trim_start_matches("upstream:"))
                    .collect::<Vec<_>>(),
            })
        })
        .collect();
    serde_json::json!({"contract": CONTRACT, "settings": settings}).to_string()
}

#[cfg(test)]
mod tests {
    #[derive(Clone, Copy, Debug, PartialEq)]
    enum Chroma {
        Half,
        Full,
    }

    crate::settings! {
        quality: f32, "upstream:Config::with_quality", 0.1..=100.0;
        passes: u8, "upstream:Config::with_passes Config::with_steps", 1..=10;
        sharp: bool, "upstream:Config::with_sharp";
        chroma: Chroma, "upstream:Config::with_chroma",
            {"420" => Chroma::Half, "444" => Chroma::Full};
    }

    fn read(arguments: &[&str]) -> Result<Settings, String> {
        let arguments: Vec<_> = arguments.iter().map(ToString::to_string).collect();
        super::from_arguments(&arguments).map_err(|e| e.to_string())
    }

    #[test]
    fn a_setting_that_is_not_given_stays_open() {
        let settings = read(&["quality=80", "chroma=444"]).unwrap();
        assert_eq!(settings.quality, Some(80.0));
        assert_eq!(settings.chroma, Some(Chroma::Full));
        assert_eq!((settings.passes, settings.sharp), (None, None));
    }

    #[test]
    fn anything_that_does_not_fit_is_an_error() {
        for (argument, message) in [
            ("speed=1", "there is no setting called speed"),
            ("quality=101", "quality=101 is outside 0.1 to 100"),
            ("quality=NaN", "quality=NaN is not a valid float"),
            ("passes=0", "passes=0 is outside 1 to 10"),
            ("passes=2.5", "passes=2.5 is not a valid int"),
            ("sharp=yes", "sharp=yes is not a valid bool"),
            ("chroma=422", "chroma=422 is not one of 420, 444"),
            ("quality", "expected --param key=value, got quality"),
        ] {
            assert_eq!(read(&[argument]).err().as_deref(), Some(message));
        }
        let twice = read(&["passes=1", "passes=2"]).err();
        assert_eq!(twice.as_deref(), Some("passes is given twice"));
    }

    #[test]
    fn the_description_is_the_contract() {
        let described = super::describe::<Settings>();
        assert_eq!(
            described,
            concat!(
                r#"{"contract":1,"settings":["#,
                r#"{"choices":[],"kind":"float","max":100.0,"min":0.1,"name":"quality","upstream":["Config::with_quality"]},"#,
                r#"{"choices":[],"kind":"int","max":10.0,"min":1.0,"name":"passes","upstream":["Config::with_passes","Config::with_steps"]},"#,
                r#"{"choices":[],"kind":"bool","max":null,"min":null,"name":"sharp","upstream":["Config::with_sharp"]},"#,
                r#"{"choices":["420","444"],"kind":"choice","max":null,"min":null,"name":"chroma","upstream":["Config::with_chroma"]}]}"#
            )
        );
    }
}
