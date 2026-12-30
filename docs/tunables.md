# Settings

<!-- Written by ./bench docs from implementations/*/*/. Do not edit. -->

What each codec can be set to, in the words of its authors where they describe it. A setting that is not given is left to the library. Settings that are left out are listed with the reason.

## JPEG

### gamut-jpeg-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 1 to 100 | Sets the quality, **clamped** to 1..=100 (higher is better/larger). Quality 50 uses the Annex K tables verbatim; 100 uses all-1 tables. Clamping (rather than rejecting) matches libjpeg's jpeg_set_quality. |
| `jpegli` | true, false | Selects jpegli's quality control: the quantization tables jpegli_set_distance builds for the JpegliConfig's butteraugli distance, instead of the quality-scaled Annex K tables of Self::with_quality. |
| `adaptive_quantization` | true, false | Selects jpegli's adaptive quantization (jpegli_enable_adaptive_quantization, on by default in cjpegli): the coefficients come from jpegli's own pipeline — float colour conversion and box downsampling, its float DCT, and a per-coefficient … |
| `standard_tables` | true, false | Selects jpegli's standard-table mode (jpegli_use_standard_quant_tables, what cjpegli --std_quant sets): a YCbCr frame takes the T.81 Annex K luminance and chrominance tables (LUMINANCE, CHROMINANCE) |
| `trellis` | none, trellis, adaptive | Selects how quantized coefficients are chosen (RdOptimization): plain nearest rounding (the default — output bytes unchanged), per-block AC trellis, or trellis with per-block adaptive λ. |
| `process` | baseline, optimized, progressive-libjpeg, progressive-mozjpeg | Selects the coding Process: baseline with the typical tables (the default), baseline with tables fitted to the image (Process::Optimized), or progressive with a ProgressiveScript (Process::Progressive). |
| `subsampling` | 420, 422, 440, 444 | Sets the chroma ChromaSubsampling used for colour (Rgb8) input. No effect on grayscale. In JpegColorMode::Xyb it subsamples the B channel alone (Self::with_color_mode). |
| `color` | ycbcr, xyb | Selects the colour space colour (Rgb8) input is coded in (JpegColorMode). The default JpegColorMode::Ycbcr is the frozen JFIF path. |

### gamut-jpeg-lossless-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `predictor` | 1, 2, 3, 4, 5, 6, 7 | Selects the Predictor (Ss) every sample past the first line and column is coded against. |

Left out of gamut-jpeg:

| Upstream | Why |
| --- | --- |
| `JpegDecoder::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `JpegEncoder::with_backend` | Set by the benchmark. |
| `JpegEncoder::with_{density,exif,icc_profile,xmp}` | Describes the picture. |
| `JpegliConfig::with_input_transfer` | Describes the picture. |
| `JpegEncoder::with_quant_tables` | Tables of one's own. quality and jpegli choose tables. |
| `{JpegEncoder,LosslessEncoder}::with_restart_interval` | Restart markers only add bytes. They help with damaged files. |
| `LosslessEncoder::with_point_transform` | Drops bits, so the file is no longer lossless. |

### image-jpeg-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 1 to 100 | Create a new encoder that writes its output to w, and has the quality parameter quality with a value in the range 1-100 where 1 is the worst and 100 is the best. |

Left out of image-jpeg:

| Upstream | Why |
| --- | --- |
| `JpegEncoder::set_pixel_density` | Describes the picture. |

Left out of jpeg-decoder:

| Upstream | Why |
| --- | --- |
| `Decoder::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

### jpeg-encoder-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 1 to 100 | Create a new encoder with the given quality The quality must be between 1 and 100 where 100 is the highest image quality.<br> By default, quality settings below 90 use a chroma subsampling (2x2 / 4:2:0) |
| `progressive` | true, false | Controls if progressive encoding is used. By default, progressive encoding uses 4 scans.<br> Use [set_progressive_scans](Encoder::set_progressive_scans) to use a different number of scans |
| `progressive_scans` | 2 to 64 | Set number of scans per component for progressive encoding Number of scans must be between 2 and 64. There is at least one scan for the DC coefficients and one for the remaining 63 AC coefficients. |
| `optimize_coding` | true, false | Set if optimized huffman table should be created Optimized tables result in slightly smaller file sizes but decrease encoding performance. |
| `subsampling` | 420, 422, 440, 444 | Set chroma subsampling factor |
| `subsampling_method` | nearest, average | Set the chroma subsampling method |
| `quant_table` | default, flat, ms-ssim, psnr-hvs, imagemagick, klein, dental, visual-detection, improved-detection | Set quantization tables for luma and chroma components |

Left out of jpeg-encoder:

| Upstream | Why |
| --- | --- |
| `Encoder::set_density` | Describes the picture. |
| `Encoder::set_restart_interval` | Restart markers only add bytes. They help with damaged files. |

### jpegli-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 1 to 100 |  |
| `distance` | 0 to 25 |  |
| `quality_control` | quality, distance |  |
| `progressive_level` | 0 to 2 |  |
| `optimize_coding` | true, false |  |
| `adaptive_quantization` | true, false |  |
| `standard_tables` | true, false |  |
| `smoothing_factor` | 0 to 100 |  |
| `subsampling` | 420, 422, 440, 444 |  |
| `color` | ycbcr, xyb |  |

Left out of jpegli:

| Upstream | Why |
| --- | --- |
| `JpegSettings::{target_size,psnr_target,search_tolerance,min_distance,max_distance}` | Searches for a size or PSNR by encoding many times. |
| `jpegli_set_psnr` | Searches for a PSNR by encoding many times. |
| `JpegSettings::{libjpeg_quality,libjpeg_chroma_subsampling}` | Copies the size of a libjpeg file, for comparisons. |
| `JpegSettings::app_data` | Metadata. |
| `JpegSettings::{quality,distance,progressive_level}` | The same as the functions of the C API. |
| `jpegli_set_{colorspace,input_format,cicp_transfer_function,marker_processor,output_format}` | Describes the picture. |
| `jpegli_set_linear_quality` | The same scale as jpegli_set_quality, in percent. |

### libjpeg-turbo-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 1 to 100 |  |
| `progressive` | true, false |  |
| `subsampling` | 420, 422, 440, 444 |  |
| `optimize_coding` | true, false | TRUE=optimize entropy encoding parms |
| `dct_method` | islow, ifast, float | DCT algorithm selector |
| `smoothing_factor` | 0 to 100 | 1..100, or 0 for no input smoothing |
| `lossless_predictor` | 1 to 7 |  |

Left out of libjpeg-turbo:

| Upstream | Why |
| --- | --- |
| `jpeg_compress_struct::{CCIR601_sampling,JFIF_*,X_density,Y_density,density_unit,write_*,data_precision,image_*,in_color_space,input_*,jpeg_color_space,num_components,raw_data_in,dest,q_scale_factor,quant_tbl_ptrs,dc_huff_tbl_ptrs,ac_huff_tbl_ptrs}` | Describes the picture and the file, or is set through a function. |
| `jpeg_compress_struct::{arith_*,do_fancy_downsampling,scale_num,scale_denom,jpeg_width,jpeg_height,min_DCT_*,block_size,lim_Se,natural_order}` | Not in this build, or read by almost no decoder. |
| `jpeg_compress_struct::restart_*` | Restart markers only add bytes. They help with damaged files. |
| `jpeg_compress_struct::{num_scans,scan_info,script_space*}` | Set through jpeg_simple_progression. |
| `jpeg_compress_struct::{Ss,Se,Ah,Al,MCU*,blocks_in_MCU,comps_in_scan,cur_comp_info,next_scanline,progressive_mode,max_*_samp_factor,total_iMCU_rows,cconvert,coef,downsample,entropy,fdct,main,marker,master,prep}` | Internal state. |
| `jpeg_set_linear_quality` | The same scale as jpeg_set_quality, in percent. |
| `jpeg_set_colorspace` | Photos are stored as YCbCr. Lossless files use RGB. |

### mozjpeg-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 1 to 100 |  |
| `progressive` | true, false |  |
| `subsampling` | 420, 422, 440, 444 |  |
| `optimize_coding` | true, false | TRUE=optimize entropy encoding parms |
| `dct_method` | islow, ifast, float | DCT algorithm selector |
| `smoothing_factor` | 0 to 100 | 1..100, or 0 for no input smoothing |
| `compress_profile` | max-compression, fastest | compression profile |
| `optimize_scans` | true, false | TRUE=optimize progressive coding scans |
| `trellis_quant` | true, false | TRUE=use trellis quantization |
| `trellis_quant_dc` | true, false | TRUE=use trellis quant for DC coefficient |
| `trellis_eob_opt` | true, false | TRUE=optimize for sequences of EOB |
| `use_lambda_weight_tbl` | true, false | TRUE=use lambda weighting table |
| `use_scans_in_trellis` | true, false | TRUE=use scans in trellis optimization |
| `trellis_q_opt` | true, false | TRUE=optimize quant table in trellis loop |
| `overshoot_deringing` | true, false | TRUE=preprocess input to reduce ringing of edges on white background |
| `base_quant_tbl_idx` | 0 to 8 | base quantization table index |
| `dc_scan_opt_mode` | 0 to 2 | DC scan optimization mode |
| `trellis_freq_split` | 0 to 63 | splitting point for frequency in trellis quantization |
| `trellis_num_loops` | 1 to 50 | number of trellis loops |
| `lambda_log_scale1` | 0 to 30 |  |
| `lambda_log_scale2` | 0 to 30 |  |
| `trellis_delta_dc_weight` | 0 to 1 |  |

Left out of mozjpeg:

| Upstream | Why |
| --- | --- |
| `jpeg_compress_struct::{CCIR601_sampling,JFIF_*,X_density,Y_density,density_unit,write_*,data_precision,image_*,in_color_space,input_*,jpeg_color_space,num_components,raw_data_in,dest,q_scale_factor,quant_tbl_ptrs,dc_huff_tbl_ptrs,ac_huff_tbl_ptrs}` | Describes the picture and the file, or is set through a function. |
| `jpeg_compress_struct::{arith_*,do_fancy_downsampling,scale_num,scale_denom,jpeg_width,jpeg_height,min_DCT_*,block_size,lim_Se,natural_order}` | Not in this build, or read by almost no decoder. |
| `jpeg_compress_struct::restart_*` | Restart markers only add bytes. They help with damaged files. |
| `jpeg_compress_struct::{num_scans,scan_info,script_space*}` | Set through jpeg_simple_progression. |
| `jpeg_compress_struct::{Ss,Se,Ah,Al,MCU*,blocks_in_MCU,comps_in_scan,cur_comp_info,next_scanline,progressive_mode,max_*_samp_factor,total_iMCU_rows,cconvert,coef,downsample,entropy,fdct,main,marker,master,prep}` | Internal state. |
| `jpeg_set_linear_quality` | The same scale as jpeg_set_quality, in percent. |
| `jpeg_set_colorspace` | Photos are stored as YCbCr. Lossless files use RGB. |

### zenjpeg-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 0 to 100 | Create a YCbCr encoder configuration. YCbCr is the standard JPEG color space, compatible with all decoders. # Arguments - quality: Quality level (0-100 for jpegli scale, or use Quality::* variants) |
| `color` | ycbcr, rgb, xyb, xyb-b-quarter | Create a YCbCr encoder configuration. YCbCr is the standard JPEG color space, compatible with all decoders. # Arguments - quality: Quality level (0-100 for jpegli scale, or use Quality::* variants) |
| `subsampling` | 420, 422, 440, 444 | Create a YCbCr encoder configuration. YCbCr is the standard JPEG color space, compatible with all decoders. # Arguments - quality: Quality level (0-100 for jpegli scale, or use Quality::* variants) |
| `optimization` | zen-baseline, zen-progressive, jpegli-baseline, jpegli-progressive, mozjpeg-baseline, mozjpeg-progressive, mozjpeg-max, hybrid-baseline, hybrid-progressive, hybrid-max |  |
| `scans` | baseline, progressive, progressive-mozjpeg, progressive-search, smallest, smallest-search | Set the scan mode (baseline vs progressive, with script strategy). This is the preferred way to configure progressive encoding. |
| `huffman` | optimize, fixed, fixed-annex-k | Set the Huffman table strategy. Accepts bool, HuffmanStrategy, or HuffmanTableSet. - true → HuffmanStrategy::Optimize (two-pass, smallest files) - false → HuffmanStrategy::Fixed (single-pass, ~2.5% larger) |
| `quant_source` | jpegli, mozjpeg | Set the quantization table source. Convenience method. Prefer quant_table_config() for full control — it bundles table source, chroma layout, and custom tables into one type-safe enum. |
| `separate_chroma_tables` | true, false | Use separate quantization tables for Cb and Cr components. When enabled (default), uses 3 quantization tables: - Table 0: Y (luma) - Table 1: Cb (blue chroma) - Table 2: Cr (red chroma) |
| `auto_optimize` | true, false | Enable automatic optimization for best quality/size tradeoff. When enabled, applies hybrid trellis quantization (AQ + rate-distortion optimization) that beats both jpegli and mozjpeg across most quality levels. |
| `adaptive_quantization` | true, false | Enable or disable adaptive quantization (jpegli AQ). When enabled (default), the encoder computes per-block AQ strengths from luminance data, adjusting quantization to allocate more bits to smooth areas and fewer to textured areas. |
| `allow_16bit_quant_tables` | true, false | Allow 16-bit quantization tables. When enabled, quantization values can exceed 255, using 16-bit DQT markers and SOF1 (extended sequential) when needed. |
| `deringing` | true, false | Enable or disable overshoot deringing (enabled by default). Deringing reduces ringing artifacts on white backgrounds by smoothing hard edges. It allows pixel values to "overshoot" beyond the displayable range. |
| `downsampling` | box, gamma-aware, sharp | Set the chroma downsampling method. Only affects RGB/RGBX input with chroma subsampling enabled. Ignored for grayscale, YCbCr input, or 4:4:4 subsampling. |
| `pre_blur` | 0 to 10 | Set Gaussian blur sigma applied before encoding (0.0 = disabled). A mild blur (σ ≈ 0.4) before JPEG encoding reduces file size ~5% with negligible perceptual quality loss (butteraugli delta < 0.2). |

Left out of zenjpeg:

| Upstream | Why |
| --- | --- |
| `DecodeConfig::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `EncoderConfig::{add_*,encode_record,record_history,with_segments}` | Describes the picture. |
| `EncoderConfig::{color_mode,sharp_yuv,optimize_huffman,scan_mode,scan_strategy,optimize_scans,force_baseline}` | Another way to set color, downsampling, huffman or scans. |
| `EncoderConfig::{restart_mcu_rows*,force_restart_markers}` | Restart markers only add bytes. They help with damaged files. |
| `EncoderConfig::{custom_huffman_tables,tables,quant_table_config,trellis}` | Tables and numbers of one's own. optimization and quant_source choose them. |
| `EncoderConfig::{with_internal_params,edge_padding_internal}` | For experts only or internal, says zenjpeg. |
| `EncoderConfig::{boundary_rd,parallel}` | Needs a Cargo feature that is off unless asked. |
| `EncoderConfig::tiny_file_mode` | Only for tiny pictures. |
| `EncoderConfig::aq_mode` | Takes a type that zenjpeg does not export. |

Left out of zune-jpeg:

| Upstream | Why |
| --- | --- |
| `DecoderOptions::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

Nothing to set: `gamut-jpeg-decode`, `jpeg-decoder-decode`, `jpegli-decode`, `libjpeg-turbo-decode`, `mozjpeg-decode`, `zenjpeg-decode`, `zune-jpeg-decode`.

## PNG

### gamut-png-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `effort` | 0 to 3 | Sets all five size/time knobs at once from a Effort rung — the composed effort dial (issue #484). |
| `level` | store, fast, default, best | Sets the DEFLATE compression Level used for the image data. Level::Best is the space-efficient (slow) setting. |
| `deflate_passes` | 0 to 255 | Sets the Level::Best refinement budget: the maximum number of optimal-parse refinement passes (see DeflateEncoder::with_deflate_passes) |
| `optimal_parse_limit` | 1 to 1073741824 | Sets the Level::Best optimal-parse limit: the largest span the shortest-path parse handles in one piece (see DeflateEncoder::with_optimal_parse_limit), defaulting to DeflateEncoder::DEFAULT_OPTIMAL_PARSE_LIMIT (1 MiB). |
| `filter` | none, sub, up, average, paeth, min-sum-abs, min-entropy, min-bigrams, min-trial-deflate, brute-force | Sets the scanline FilterStrategy. |
| `auto_reduce` | true, false | Enables automatic lossless reduction of any EncodeImage input to a smaller encoding when it does not change any pixel: greyscale (at the smallest exactly-representable bit depth), palette, alpha-channel drop, and 16→8 demotion when every … |

Left out of gamut-png:

| Upstream | Why |
| --- | --- |
| `PngDecoder::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `PngEncoder::with_{backend,threads}` | Set by the benchmark. |
| `PngEncoder::with_{background,c2pa*,chromaticities,cicp,compressed_text,content_light_level,exif,gamma,icc_profile*,international_text,mastering_display,physical_dimensions,png_metadata,significant_bits,srgb,text,time,xmp}` | Describes the picture. |
| `PngEncoder::with_{palette_order,transparent_cleanup}` | The photos have no palette and are opaque. |

### image-png-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `compression` | uncompressed, fast, default, best | DEFLATE compression level of a PNG encoder. The default setting is Fast. |
| `level` | 1 to 9 | DEFLATE compression level of a PNG encoder. The default setting is Fast. |
| `filter` | none, sub, up, average, paeth, adaptive | Filter algorithms used to process image data to improve compression. The default filter is Adaptive. |

### libpng-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `compression` | 0 to 9 |  |
| `strategy` | default, filtered, huffman, rle, fixed |  |
| `memory_level` | 1 to 9 |  |
| `window_bits` | 8 to 15 | If PNG_WRITE_OPTIMIZE_CMF_SUPPORTED is defined, libpng will use a smaller value of window_bits if it can do so safely. |
| `filter` | none, sub, up, avg, paeth, fast, all | Allow the application to select one or more row filters to use. |

Left out of libpng:

| Upstream | Why |
| --- | --- |
| `png_set_filter_heuristics*` | No longer does anything. |
| `png_set_compression_buffer_size` | Only how much libpng passes on at a time. |
| `png_set_compression_method` | PNG has one method. |
| `png_set_text_compression_*` | Text and other extra chunks. |

### oxipng-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `level` | 0 to 6 |  |
| `compression` | 0 to 12 | Which DEFLATE (zlib) algorithm to use Default: Libdeflater |
| `zopfli` | 1 to 1000 | Which DEFLATE (zlib) algorithm to use Default: Libdeflater |
| `filter` | none, sub, up, average, paeth, min-sum, entropy, bigrams, big-ent | Which FilterStrategy to try on the file Default: None,Sub,Entropy,Bigrams |
| `fast_evaluation` | true, false | Whether to use fast evaluation to pick the best filter Default: true |
| `interlace` | true, false | Whether to change the interlacing of the file. - None will not change the current interlacing. - Some(x) will turn interlacing on or off. Default: Some(false) |

Left out of oxipng:

| Upstream | Why |
| --- | --- |
| `Options::{fix_errors,force,idat_recoding,max_decompressed_size,strip,timeout}` | For an existing PNG file, or a limit. |
| `Options::{optimize_alpha,scale_16}` | The photos are opaque and have 8 bits. |
| `Options::{bit_depth,color_type,grayscale,palette}_reduction` | On unless turned off, and only for pictures with few colours. |

### spng-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `compression` | 0 to 9 |  |
| `window_bits` | 9 to 15 |  |
| `memory_level` | 1 to 9 |  |
| `strategy` | default, filtered, huffman, rle, fixed |  |
| `filter` | disabled, none, sub, up, avg, paeth, all |  |

Left out of spng:

| Upstream | Why |
| --- | --- |
| `SPNG_{CHUNK_COUNT_LIMIT,KEEP_UNKNOWN_CHUNKS,TEXT_*}` | Text and other extra chunks. |
| `SPNG_ENCODE_TO_BUFFER` | Where the output goes. |
| `SPNG_DECODE_*` | Transparency, gamma and row-by-row reading, which photos do not need. |

### zenpng-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `effort` | 0 to 200 | Set compression level. PNG compression level. |
| `near_lossless_bits` | 0 to 4 | Set near-lossless bit rounding (0-4). Near-lossless: number of least-significant bits to round (0-4). When set to N > 0, each 8-bit sample has its lowest N bits rounded to the nearest multiple of 2^N. |

Left out of zenpng:

| Upstream | Why |
| --- | --- |
| `PngDecodeConfig::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `EncodeConfig::{max_threads,with_parallel}` | Set by the benchmark. |
| `EncodeConfig::{phys_unit,pixels_per_unit_*,text_chunks,unknown_chunks,with_{chromaticities,cicp,content_light_level*,last_modified,mastering_display*,phys,source_gamma,srgb_intent,text}}` | Describes the picture. |
| `EncodeConfig::with_preserve_transparent_rgb` | The photos are opaque. |
| `EncodeConfig::with_filter` | Has only one value, Auto. |
| `EncodeConfig::with_downcast` | Only for pictures with few colours. |
| `EncodeConfig::with_decode_segments` | Only adds bytes, so several threads can decode. |
| `EncodeConfig::with_{min_effort_time_budget_ms,small_image_buffer_pixels}` | Only for small pictures. |
| `EncodeConfig::with_internal_params` | For experts only, says zenpng. |

### zune-png-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `compression` | none, fastest, fast, balanced, high | Set how hard the PNG encoder compresses, see PngCompression. The default is PngCompression::Balanced. |

Left out of zune-png:

| Upstream | Why |
| --- | --- |
| `DecoderOptions::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `EncoderOptions::set_num_threads` | Not used, the encoder has one thread. |
| `EncoderOptions::set_{width,height,colorspace,depth,intensity_target,strip_metadata}` | Describes the picture. |
| `EncoderOptions::set_{gif_*,jpeg_*}` | For the other formats. |
| `EncoderOptions::set_{effort,quality}` | Not used by zune-png. compression is what it reads. |

Nothing to set: `gamut-png-decode`, `image-png-decode`, `libpng-decode`, `spng-decode`, `zenpng-decode`, `zune-png-decode`.

## WebP

### gamut-webp-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `preset` | default, picture, photo, drawing, icon, text | Applies a lossy preset the way libwebp's WebPConfigPreset does: selects WebpMode::Lossy and sets sns_strength, filter_strength, filter_sharpness and segments to the preset's values. |
| `quality` | 0 to 100 | Quality, 0..=100. Values above 100 behave as 100 (the encoder clamps silently) — a frozen contract. |
| `method` | 0 to 6 | Compression effort (libwebp's method, 0..=6): how hard the encoder searches, and therefore how long it takes and how small the result is. Applies to **both** modes. It never changes the decoded pixels of a lossless encode |
| `segments` | 1 to 4 | The most segments a frame's macroblocks are split into, 1..=4 (libwebp's segments, cwebp's -segments, default 4); 0 behaves as 1 and values above 4 as 4. |
| `sns_strength` | 0 to 100 | Spatial-noise-shaping strength, 0..=100 (libwebp's sns_strength, cwebp's -sns, default 50 as in libwebp); values above 100 behave as 100. |
| `filter_strength` | 0 to 100 | Loop-filter (deblocking) strength, 0..=100 (libwebp's filter_strength, cwebp's -f, default 60 as in libwebp); values above 100 behave as 100. 0 turns the loop filter off. |
| `filter_sharpness` | 0 to 7 | Loop-filter sharpness, 0..=7 (libwebp's filter_sharpness, cwebp's -sharpness, default 0); values above 7 behave as 7. |
| `autofilter` | true, false | Search each segment's loop-filter level against the source rather than keep the one filter_strength derives (libwebp's autofilter, cwebp's -af, libvips' smart_deblock); default false, as in libwebp. |
| `sharp_yuv` | false, true | How the lossy encoder derives 4:2:0 chroma from RGB. The default ChromaDownsampling::Box averages each 2×2 block |
| `target_size` | 1 to 1073741824 | A byte budget for the whole file, or None (the default) to encode once at quality — libwebp's target_size (cwebp's -size, libvips' target_size). |
| `target_psnr` | 1 to 99 | A fidelity target, or None (the default) to encode once at quality — libwebp's target_PSNR (cwebp's -psnr). |
| `passes` | 1 to 255 | The most encodes a target_size or target_psnr search may run (libwebp's pass, libvips' passes); default 3. 0 behaves as 1, which encodes once at quality. The search may stop sooner (see target_size). |

### gamut-webp-lossless-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `preset` | 0 to 9 | Applies a lossless preset the way libwebp's WebPConfigLosslessPreset does (cwebp -z N): selects WebpMode::Lossless and sets effort and quality to the preset's pair, leaving every other field as it was. |
| `quality` | 0 to 100 | Quality, 0..=100. Values above 100 behave as 100 (the encoder clamps silently) — a frozen contract. |
| `method` | 0 to 6 | Compression effort (libwebp's method, 0..=6): how hard the encoder searches, and therefore how long it takes and how small the result is. Applies to **both** modes. It never changes the decoded pixels of a lossless encode |
| `near_lossless` | 0 to 99 | Near-lossless strength, or None (the default) for off — bit-exact. Applies to WebpMode::Lossless only, and is ignored for WebpMode::Lossy. |

Left out of gamut-webp:

| Upstream | Why |
| --- | --- |
| `WebpDecoder::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `WebpConfig::{mode,threads}` | Set by the benchmark. |
| `WebpConfig::{alpha_*,exact}` | The photos are opaque. |
| `WebpEncoder::with_{alpha_*,autofilter,chroma_downsampling,effort,exact,filter_*,near_lossless,passes,segments,sns_strength,target_*,threads}` | The same as the field of WebpConfig. |
| `WebpEncoder::with_backend` | Set by the benchmark. |
| `WebpEncoder::with_{c2pa*,exif,icc_profile,unknown_chunks,xmp}` | Describes the picture. |

### image-webp-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 0 to 100 | A quality value for the lossy encoding that must be between 0 and 100. Defaults to 95. |
| `predictor_transform` | true, false | Use a predictor transform. Enabled by default. |

### libwebp-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `preset` | default, picture, photo, drawing, icon, text |  |
| `quality` | 0 to 100 | between 0 and 100. For lossy, 0 gives the smallest size and 100 the largest. For lossless, this parameter is the amount of effort put into the compression: 0 is the fastest but gives larger files compared to the slowest, but best, 100. |
| `lossless` | true, false | Lossless encoding (0=lossy(default), 1=lossless). |
| `method` | 0 to 6 | quality/speed trade-off (0=fast, 6=slower-better) |
| `image_hint` | default, picture, photo, graph | Hint for image type (lossless only for now). |
| `target_size` | 0 to 1073741824 | if non-zero, set the desired target size in bytes. Takes precedence over the 'compression' parameter. |
| `target_psnr` | 0 to 99 | if non-zero, specifies the minimal distortion to try to achieve. Takes precedence over target_size. |
| `segments` | 1 to 4 | maximum number of segments to use, in [1..4] |
| `sns_strength` | 0 to 100 | Spatial Noise Shaping. 0=off, 100=maximum. |
| `filter_strength` | 0 to 100 | range: [0 = off .. 100 = strongest] |
| `filter_sharpness` | 0 to 7 | range: [0 = off .. 7 = least sharp] |
| `filter_type` | 0 to 1 | filtering type: 0 = simple, 1 = strong (only used if filter_strength > 0 or autofilter > 0) |
| `autofilter` | true, false | Auto adjust filter's strength [0 = off, 1 = on] |
| `passes` | 1 to 10 | number of entropy-analysis passes (in [1..10]). |
| `preprocessing` | 0 to 7 | preprocessing filter: 0=none, 1=segment-smooth, 2=pseudo-random dithering |
| `partitions` | 0 to 3 | log2(number of token partitions) in [0..3]. Default is set to 0 for easier progressive decoding. |
| `partition_limit` | 0 to 100 | quality degradation allowed to fit the 512k limit on prediction modes coding (0: no degradation, 100: maximum possible degradation). |
| `low_memory` | true, false | If set, reduce memory usage (but increase CPU use). |
| `near_lossless` | 0 to 100 | Near lossless encoding [0 = max loss .. 100 = off (default)]. |
| `sharp_yuv` | true, false | if needed, use sharp (and slow) RGB->YUV conversion |
| `qmin` | 0 to 100 | minimum permissible quality factor |
| `qmax` | 0 to 100 | maximum permissible quality factor |

Left out of libwebp:

| Upstream | Why |
| --- | --- |
| `WebPConfig::alpha_*` | The photos are opaque. |
| `WebPConfig::exact` | The photos are opaque. |
| `WebPConfig::emulate_jpeg_size` | Only moves the quality scale. |
| `WebPConfig::show_compressed` | Returns the decoded picture for debugging. |
| `WebPConfig::thread_level` | Follows the number of threads of the run. |
| `WebPConfig::use_delta_palette` | Reserved, does nothing. |
| `WebPDecoderOptions::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

### zenwebp-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `preset` | default, picture, photo, drawing, icon, text, auto | Apply a content-aware preset (overrides SNS, filter, sharpness defaults). |
| `quality` | 0 to 100 | Set encoding quality (0.0 = smallest file, 100.0 = best quality). Encoding quality (0.0 = smallest, 100.0 = best). Default: 75.0. |
| `method` | 0 to 6 | Set method (0 = fastest, 6 = slowest but best compression). Quality/speed tradeoff (0 = fast, 6 = slower but better). Default: 4. |
| `segments` | 1 to 4 | Override number of segments for adaptive quantization (1-4). Number of segments (1-4). None = use preset default. |
| `sns_strength` | 0 to 100 | Override spatial noise shaping strength (0-100). Higher values preserve more texture detail. Spatial noise shaping strength (0-100). None = use preset default. |
| `filter_strength` | 0 to 100 | Override loop filter strength (0-100). Higher values produce smoother output. Loop filter strength (0-100). None = use preset default. |
| `filter_sharpness` | 0 to 7 | Override loop filter sharpness (0-7). Loop filter sharpness (0-7). None = use preset default. |
| `target_size` | 1 to 1073741824 | Target output file size in bytes (encoder will adjust quality). Target file size in bytes (0 = disabled). Default: 0. |
| `target_psnr` | 1 to 99 | Target PSNR in dB (encoder will adjust quality). Target PSNR in dB (0.0 = disabled). Default: 0.0. |
| `target_zensim` | 0 to 100 | Target a perceptual zensim score (closed-loop adaptive encode). Accepts either a bare f32 (uses ZensimTarget::new defaults — overshoot=1.5, undershoot=None, max_passes=2) |

### zenwebp-lossless-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 0 to 100 | Set encoding effort (0.0 = fastest, 100.0 = best compression). Encoding effort (0.0 = fastest, 100.0 = best compression). Default: 75.0. |
| `method` | 0 to 6 | Set method (0 = fastest, 6 = slowest but best compression). Quality/speed tradeoff (0 = fast, 6 = slower but better). Default: 4. |
| `near_lossless` | 0 to 100 | Enable near-lossless preprocessing (0 = max preprocessing, 100 = off). Values < 100 allow slight color changes to improve compression while maintaining the illusion of lossless quality. |

Left out of zenwebp:

| Upstream | Why |
| --- | --- |
| `{LosslessConfig,LossyConfig}::with_{limits,max_dimensions,max_memory}` | Limits. |
| `{LosslessConfig::with_{alpha_quality,exact},LossyConfig::with_alpha_*}` | The photos are opaque. |
| `LosslessConfig::with_target_size` | Not used, says zenwebp. |
| `LossyConfig::with_{cost_model,internal_params,multi_pass_stats,partition_limit,sharp_yuv,sharp_yuv_config,smooth_segment_map}` | For experts only, says zenwebp, and behind a private Cargo feature. |

Nothing to set: `gamut-webp-decode`, `image-webp-decode`, `libwebp-decode`, `zenwebp-decode`.

## AVIF

### dav1d-decode

| Setting | Values | What it does |
| --- | --- | --- |
| `planes` | true, false |  |

Left out of dav1d:

| Upstream | Why |
| --- | --- |
| `{avifDecoder,Dav1dSettings}::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

### gamut-avif-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `lossless` | true, false | Creates an encoder that produces a **lossless** still image — the decoded output is bit-exact to the input. This is the default mode, so AvifEncoder::new and AvifEncoder::default return the same encoder |
| `quality` | 0 to 100 | Creates an encoder that produces a **lossy** still image at the given quality (0..=100, higher = larger output, closer to the source; values above 100 are clamped). |
| `effort` | 0 to 3 | Selects how much mode-decision search the AV1 encode runs: a Effort preset trading search for encode time, applied to **every** AV1 still of the file — the colour item and the alpha auxiliary alike. |
| `chroma` | 420, 422, 444 | Selects how chroma is sampled relative to luma — the geometry half of the space/quality tradeoff, and the half that decides which decoders can read the result. AvifMode::Lossy defaults to ChromaSubsampling::Cs420 (AV1 Main profile). |
| `matrix` | identity, bt709, bt601, ycgco | Selects the CICP matrix the samples are coded through — the colour half of the space/quality tradeoff. |
| `range` | limited, full | Selects the signal range the coded samples occupy, signalled in colr and the AV1 sequence header. Defaults to ColorRange::Full, the AVIF ecosystem's default. Ignored by AvifMode::Lossless, by an identity-matrix encode and by a Gray8 one. |
| `depth` | 8, 10, 12 | Selects the depth the samples are coded at: BitDepth::Ten or BitDepth::Twelve for any input, or BitDepth::Eight for an 8-bit one. |
| `auto_tiling` | true, false | Lets the encoder pick each still's tile layout from its size, as libavif's autoTiling does, in place of with_tiling's. Off by default. |
| `tile_cols_log2` | 0 to 6 | Selects the tile layout every AV1 still of the file is coded in — colour and alpha alike — as a gamut-av1 Tiling request, which the encoder clamps per frame to what AV1 §5.9.15 and the frame's level allow. |
| `tile_rows_log2` | 0 to 6 | Selects the tile layout every AV1 still of the file is coded in — colour and alpha alike — as a gamut-av1 Tiling request, which the encoder clamps per frame to what AV1 §5.9.15 and the frame's level allow. |

### gamut-avif-decode

| Setting | Values | What it does |
| --- | --- | --- |
| `planes` | true, false |  |

Left out of gamut-avif:

| Upstream | Why |
| --- | --- |
| `AvifDecoder::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `AvifEncoder::with_{backend,threads}` | Set by the benchmark. |
| `AvifEncoder::with_{alpha_mode,alpha_quality,opaque_alpha}` | The photos are opaque. |
| `AvifEncoder::with_{c2pa*,exif,xmp,icc_profile,thumbnail,orientation,pixel_aspect_ratio,clean_aperture,content_light_level,mastering_display,primaries,transfer}` | Describes the picture. |

### libavif-decode

| Setting | Values | What it does |
| --- | --- | --- |
| `planes` | true, false |  |

### libavif-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 0 to 100 | Encode quality for the YUV image, in [AVIF_QUALITY_WORST - AVIF_QUALITY_BEST]. |
| `speed` | 0 to 10 | Speed range: [AVIF_SPEED_SLOWEST - AVIF_SPEED_FASTEST]. Slower should make for a better quality image in fewer bytes. AVIF_SPEED_DEFAULT means "Leave the AV1 codec to its default speed settings". |
| `tile_rows_log2` | 0 to 6 | Tiling splits the image into a grid of smaller images (tiles), allowing parallelization of encoding/decoding and/or incremental decoding. Tiling also allows encoding larger images. |
| `tile_cols_log2` | 0 to 6 |  |
| `auto_tiling` | true, false | If autoTiling is set to AVIF_TRUE, libavif ignores tileRowsLog2 and tileColsLog2 and automatically chooses suitable tiling values. |
| `yuv` | 420, 422, 444 |  |
| `depth` | 8, 10, 12 | all planes must share this depth; if depth>8, all planes are uint16_t internally |
| `matrix` | bt601, bt709, identity |  |
| `tune` | iq, ssim, ssimulacra2, psnr | \brief Codec control function to set visual tuning, aom_tune_metric (int) parameter The default is AOM_TUNE_PSNR. 24 |
| `tune_content` | default, screen, film | \brief Codec control function to set content type, aom_tune_content parameter - AOM_CONTENT_DEFAULT = Regular video content (default) - AOM_CONTENT_SCREEN = Screen capture content - AOM_CONTENT_FILM = Film content |
| `sharpness` | 0 to 7 | \brief Codec control function to set the sharpness parameter, unsigned int parameter. This parameter controls the level at which rate-distortion optimization of transform coefficients favors sharpness in the block. Valid range: 0..7. |
| `enable_adaptive_sharpness` | true, false | \brief Codec control to enable adaptive sharpness, which modulates sharpness based on frame QP, unsigned int parameter. Adaptive sharpness helps mitigate blocking artifacts in the low to medium quality range. - 0 = disable (default) |
| `aq_mode` | 0 to 3 | \brief Codec control function to set adaptive quantization mode, unsigned int parameter AV1 has a segment based feature that allows encoder to adaptively change quantization parameter for each segment within a frame to improve the … |
| `deltaq_mode` | 0 to 6 | \brief Codec control function to set the delta q mode, unsigned int parameter AV1 supports a delta q mode feature, that allows modulating q per superblock. |
| `deltaq_strength` | 0 to 1000 | \brief Set --deltaq-mode strength, where the value is a percentage, unsigned int parameter. Valid range: [0, 1000] |
| `enable_chroma_deltaq` | true, false | \brief Codec control function to turn on / off delta quantization in chroma planes for a sequence, int parameter - 0 = disable (default) - 1 = enable |
| `enable_qm` | true, false | \brief Codec control function to encode with quantisation matrices, unsigned int parameter AOM can operate with default quantisation matrices dependent on quantisation level and block type. - 0 = disable (default) - 1 = enable |
| `qm_min` | 0 to 15 | \brief Codec control function to set the min quant matrix flatness, unsigned int parameter AOM can operate with different ranges of quantisation matrices. As quantisation levels increase, the matrices get flatter. |
| `qm_max` | 0 to 15 | \brief Codec control function to set the max quant matrix flatness, unsigned int parameter AOM can operate with different ranges of quantisation matrices. As quantisation levels increase, the matrices get flatter. |
| `quant_b_adapt` | 0 to 1 | \brief Control to use adaptive quantize_b, int parameter |
| `disable_trellis_quant` | 0 to 3 | \brief Codec control function to encode without trellis quantization, unsigned int parameter - 0 = apply trellis quantization (default) |
| `enable_cdef` | 0 to 3 | \brief Codec control function to encode with CDEF, unsigned int parameter CDEF is the constrained directional enhancement filter which is an in-loop filter aiming to remove coding artifacts - 0 = disable - 1 = enable for all frames … |
| `enable_restoration` | true, false | \brief Codec control function to encode with Loop Restoration Filter, unsigned int parameter - 0 = disable - 1 = enable (default) \note Excluded from CONFIG_REALTIME_ONLY build. |
| `loopfilter_control` | 0 to 3 | \brief Codec control to control loop filter - 0 = Loop filter is disabled for all frames - 1 = Loop filter is enabled for all frames - 2 = Loop filter is disabled for non-reference frames - 3 = Loop filter is disabled for the frames with … |
| `enable_tx64` | true, false | \brief Codec control function to turn on / off 64-length transforms, int parameter This will enable or disable usage of length 64 transforms in any direction. - 0 = disable - 1 = enable (default) |
| `sb_size` | dynamic, 64, 128 | \brief Codec control function to set intended superblock size, unsigned int parameter By default, the superblock size is determined separately for each frame by the encoder. |
| `denoise_noise_level` | 0 to 50 | \brief Sets the noise level, int parameter |
| `enable_dnl_denoising` | true, false | \brief Control to set encoding the denoised frame from denoise-noise-level - 0 = disabled/encode the original frame - 1 = enabled/encode the denoised frame (default) |

Left out of libavif:

| Upstream | Why |
| --- | --- |
| `avifEncoder::{codecChoice,maxThreads,csOptions,data,diag,ioStats}` | Set by the benchmark, or internal. |
| `avifEncoder::{keyframeInterval,timescale,repetitionCount,creationTime,modificationTime,extraLayerCount}` | For animations and layered files. |
| `avifEncoder::{minQuantizer*,maxQuantizer*}` | Deprecated by libavif in favour of quality. |
| `avifEncoder::{qualityAlpha,qualityGainMap}` | The photos have no alpha and no gain map. |
| `avifEncoder::{scalingMode,headerFormat,sampleTransformRecipe}` | Another picture size, or a file most readers cannot open. |
| `avifImage::{width,height,yuvRange,yuvChromaSamplePosition,yuvPlanes,yuvRowBytes,imageOwns*,alpha*,colorPrimaries,transferCharacteristics,icc,exif,xmp,clli,clap,pasp,irot,imir,transformFlags,gainMap,properties,numProperties}` | The picture and its metadata. |
| `avifRGBImage::chromaDownsampling` | Sharp conversion needs libsharpyuv, which libavif leaves out unless asked. |
| `avifRGBImage::{width,height,depth,format,chromaUpsampling,avoidLibYUV,ignoreAlpha,alphaPremultiplied,isFloat,maxThreads,pixels,rowBytes}` | The picture, and how it is read back. |
| `avifImage::yuvFormat` | Set by yuv. |
| `avifDecoder::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `{AOME,AV1E}_GET_*` | Only reads a value. |
| `AOME_SET_{CPUUSED,CQ_LEVEL}` | Set by libavif from speed and quality. |
| `AV1E_SET_{LOSSLESS,TILE_COLUMNS,TILE_ROWS,AUTO_TILES,ROW_MT,FP_MT,QUANTIZER_ONE_PASS}` | Set by libavif from quality, tiles and threads. |
| `AV1E_SET_{COLOR_PRIMARIES,TRANSFER_CHARACTERISTICS,MATRIX_COEFFICIENTS,COLOR_RANGE,CHROMA_SAMPLE_POSITION,CHROMA_SUBSAMPLING_*,RENDER_SIZE}` | Describes the picture. |
| `AOME_{USE_REFERENCE,SET_{ACTIVEMAP,ROI_MAP,SCALEMODE,SPATIAL_LAYER_ID,NUMBER_SPATIAL_LAYERS,ENABLEAUTOALTREF,ENABLEAUTOBWDREF,ARNR_*,STATIC_THRESHOLD,MAX_INTRA_BITRATE_PCT}}` | Only for video. |
| `AV1E_SET_{GF_*,MIN_GF_INTERVAL,MAX_GF_INTERVAL,MAX_INTER_BITRATE_PCT,ENABLE_TPL_MODEL,ENABLE_KEYFRAME_FILTERING,FRAME_PARALLEL_DECODING,ERROR_RESILIENT_MODE,S_FRAME_MODE,FRAME_PERIODIC_BOOST,NOISE_SENSITIVITY,FORCE_VIDEO_MODE,MAX_REFERENCE_FRAMES,REDUCED_REFERENCE_SET,SVC_*,VBR_CORPUS_COMPLEXITY_LAP,RTC_EXTERNAL_RC,BITRATE_ONE_PASS_CBR,MAX_CONSEC_FRAME_DROP*,POSTENCODE_DROP_RTC,MV_COST_UPD_FREQ,ENABLE_OVERLAY,TIMING_INFO_TYPE,SKIP_POSTPROC_FILTERING}` | Only for video. |
| `AV1E_SET_{ENABLE_{ORDER_HINT,OBMC,DIST_WTD_COMP,DUAL_FILTER,MASKED_COMP,ONESIDED_COMP,INTERINTRA_*,SMOOTH_INTERINTRA,DIFF_WTD_COMP,INTERINTER_WEDGE,GLOBAL_MOTION,WARPED_MOTION,REF_FRAME_MVS},ALLOW_REF_FRAME_MVS,ALLOW_WARPED_MOTION,INTER_DCT_ONLY}` | Only for video. |
| `AV1E_SET_{ENABLE_{RECT_PARTITIONS,AB_PARTITIONS,1TO4_PARTITIONS,INTRA_EDGE_FILTER,FLIP_IDTX,RECT_TX,FILTER_INTRA,SMOOTH_INTRA,PAETH_INTRA,CFL_INTRA,DIRECTIONAL_INTRA,DIAGONAL_INTRA,ANGLE_DELTA,PALETTE,INTRABC,TX_SIZE_SEARCH},MIN_PARTITION_SIZE,MAX_PARTITION_SIZE,REDUCED_TX_TYPE_SET,INTRA_DCT_ONLY,INTRA_DEFAULT_TX_ONLY,AUTO_INTRA_TOOLS_OFF,COEFF_COST_UPD_FREQ,MODE_COST_UPD_FREQ,DV_COST_UPD_FREQ,CDF_UPDATE_MODE,DELTALF_MODE,MODE_REF_DELTA_ENABLED}` | Single coding tools. speed chooses which are worth their time. |
| `AV1E_SET_{QM_Y,QM_U,QM_V}` | Fixed quantization matrices. qm_min and qm_max let the encoder choose. |
| `AV1E_SET_{ENABLE_SUPERRES,FILM_GRAIN_TEST_VECTOR,FILM_GRAIN_TABLE,DENOISE_BLOCK_SIZE,SCREEN_CONTENT_DETECTION_MODE,ENABLE_LOW_COMPLEXITY_DECODE}` | Not for photos, or needs a file next to the photo. |
| `AV1E_SET_{NUM_TG,MTU,SINGLE_TILE_DECODING,TARGET_SEQ_LEVEL_IDX,TIER_MASK,MIN_CR}` | How the file is cut up for streaming, and size limits. |
| `{AV1E_SET_{VMAF_MODEL_PATH,PARTITION_INFO_PATH,EXTERNAL_PARTITION,EXTERNAL_RATE_CONTROL,RATE_DISTRIBUTION_INFO,FP_MT_UNIT_TEST},AV1E_ENABLE_*,AOME_SET_VALIDATE_HBD_INPUT}` | For testing libaom, or needs a file or another library. |

### libgav1-decode

| Setting | Values | What it does |
| --- | --- | --- |
| `planes` | true, false |  |

Left out of libgav1:

| Upstream | Why |
| --- | --- |
| `{avifDecoder,Libgav1DecoderSettings}::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

### rav1d-decode

| Setting | Values | What it does |
| --- | --- | --- |
| `planes` | true, false |  |

Left out of rav1d:

| Upstream | Why |
| --- | --- |
| `{avifDecoder,Dav1dSettings}::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

### rav1e-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 0 to 100 | The base quantizer to use. |
| `speed` | 0 to 10 | Settings which affect the encoding speed vs. quality trade-off. |
| `tune` | psnr, psychovisual | Metric to tune the quality for. |
| `chroma` | 420, 444 | Chroma subsampling. |
| `depth` | 8, 10 | data format and ancillary color information Bit depth. |
| `still_picture` | true, false | Still picture mode flag. |
| `low_latency` | true, false | Flag to enable low latency mode. In this mode the frame reordering is disabled. |
| `tiles` | 1 to 4096 | Total number of tiles desired. Encoder will try to optimally split to reach this number of tiles, rounded up. Overrides tile_cols and tile_rows. tile_cols: #structfield.tile_cols tile_rows: #structfield.tile_rows |

Left out of rav1e:

| Upstream | Why |
| --- | --- |
| `EncoderConfig::{width,height,sample_aspect_ratio,time_base,enable_timing_info,color_description,pixel_range,chroma_sample_position,mastering_display,content_light}` | Describes the picture. |
| `EncoderConfig::{error_resilient,*_frame_interval,set_key_frame_interval,reservoir_frame_delay}` | Only for video. |
| `EncoderConfig::{bitrate,min_quantizer}` | Aims for a bitrate, which needs more than one frame. |
| `EncoderConfig::level_idx` | A limit for hardware decoders. |
| `EncoderConfig::film_grain_params` | Needs a table of the photo's noise. |
| `EncoderConfig::{tile_cols,tile_rows}` | tiles chooses them. |
| `SpeedSettings::*` | Single coding tools. speed chooses which are worth their time. |

### svt-av1-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 0 to 100 | Encode quality for the YUV image, in [AVIF_QUALITY_WORST - AVIF_QUALITY_BEST]. |
| `speed` | 0 to 10 | Speed range: [AVIF_SPEED_SLOWEST - AVIF_SPEED_FASTEST]. Slower should make for a better quality image in fewer bytes. AVIF_SPEED_DEFAULT means "Leave the AV1 codec to its default speed settings". |
| `tile_rows_log2` | 0 to 6 | Tiling splits the image into a grid of smaller images (tiles), allowing parallelization of encoding/decoding and/or incremental decoding. Tiling also allows encoding larger images. |
| `tile_cols_log2` | 0 to 6 |  |
| `auto_tiling` | true, false | If autoTiling is set to AVIF_TRUE, libavif ignores tileRowsLog2 and tileColsLog2 and automatically chooses suitable tiling values. |
| `depth` | 8, 10 | all planes must share this depth; if depth>8, all planes are uint16_t internally |
| `tune` | vq, psnr, ssim, iq, ms-ssim | @brief Tune for a particular metric; 0: VQ, 1: PSNR, 2: SSIM, 3: IQ (Image Quality), 4: MS-SSIM, 5: VMAF. Default is 1. |
| `sharpness` | -7 to 7 | @brief Bias towards decreased/increased sharpness in the deblocking loop filter & during rate distortion Minimum value is -7 (less sharp). Maximum value is 7 (more sharp). Default is 0 (medium sharpness). |
| `aq_mode` | 0 to 2 | Adaptive quantization used within a frame. For rc_mode 0, setting this to: 0: use CQP mode 1: variance-based segmentation 2: CRF (per-frame QPs and per-SB delta-QPs derived using TPL) |
| `enable_variance_boost` | true, false | Variance Boost false = disable Variance Boost true = enable Variance Boost Default is false. |
| `variance_boost_strength` | 1 to 4 | @brief Selects the curve strength to boost low variance regions according to a fast-growing formula Default is 2 |
| `variance_octile` | 1 to 8 | @brief Picks a set of eight 8x8 variance values per superblock to determine boost Lower values enable detecting more blocks that need boosting, at the expense of more possible false positives (overall bitrate increase) |
| `variance_boost_curve` | 0 to 2 | @brief Enable the user to configure which curve variance boost uses. |
| `enable_qm` | true, false | @brief Signal to the library to enable quantisation matrices Default is false. |
| `qm_min` | 0 to 15 | @brief Min quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 8. |
| `qm_max` | 0 to 15 | @brief Max quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 15. |
| `chroma_qm_min` | 0 to 15 | @brief Min chroma quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 8. |
| `chroma_qm_max` | 0 to 15 | @brief Max chroma quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 15. |
| `luma_y_dc_qindex_offset` | -64 to 63 |  |
| `chroma_u_dc_qindex_offset` | -64 to 63 |  |
| `chroma_u_ac_qindex_offset` | -64 to 63 |  |
| `chroma_v_dc_qindex_offset` | -64 to 63 |  |
| `chroma_v_ac_qindex_offset` | -64 to 63 |  |
| `max_tx_size` | 32, 64 | @brief Limit transform sizes to the specified size 32: use transform sizes up to 32x32 pixels 64: use transform sizes up to 64x64 pixels Default is 64 Note: Setting the max transform size to 32 can be useful under some circumstances (e.g. |
| `ac_bias` | 0 to 8 | @brief Strength of the internal RD metric to bias toward high-frequency error (helps with texture preservation and film grain retention) 0.00: disable AC bias 1.00: enable AC bias with a strength of 1.00 Default is 0.00. |
| `luminance_qp_bias` | 0 to 100 | @brief Frame-level luminance-based QP bias to improve quality in low luma scenarios Works by adjusting frame-level QP based on average luminance across a frame 0: Disable luminance-based QP bias 1-100: Enable frame-level luminance-based QP … |
| `enable_dlf` | 0 to 2 | @brief Deblocking loop filter control 0: disabled 1: enabled 2: more accurate (slower) |
| `enable_cdef` | -1 to 10 | CDEF Level Default is -1. |
| `enable_restoration` | -1 to 1 | Restoration filtering enable/disable set Self-Guided (sg) mode set Wiener (wn) mode Default is -1. |
| `enable_intrabc` | true, false | @brief Enable Intra Block Copy false: off true: on (default, preset-based) Default is true. |
| `hbd_mds` | -1 to 2 | @brief High Bit-Depth Mode Decision, used to control the bit-depth of the mode decision path. -1: preset determined (auto) 0: full 8-bit MD 1: full 10-bit MD 2: hybrid 8/10-bit MD Default is -1 |
| `screen_content_mode` | 0 to 3 | Flag to signal the content being a screen sharing content type Default is 0. |
| `fast_decode` | 0 to 2 | Decoder-speed-targeted encoder optimization level (produce bitstreams that can be decoded faster). 0: No decoder-targeted speed optimization 1: Level 1 of decoder-targeted speed optimizations (faster decoder-speed than level 0) |
| `film_grain` | 0 to 50 | Film grain denoising the input picture Flag to enable the denoising Default is 0. |
| `film_grain_denoise` | 0 to 1 | @brief Determines how much denoising is used. Only applicable when film grain is ON. 0 is no denoising 1 is full denoising Default is 0. |
| `adaptive_film_grain` | true, false | @brief Toggle default film grain blocksize behavior 0: use default blocksize behavior (32x32) 1: use adaptive blocksize based on resolution - 8x8 for <4k - 16x16 for 4k Default is 1 |

Left out of svt-av1:

| Upstream | Why |
| --- | --- |
| `avifEncoder::{codecChoice,maxThreads,csOptions,data,diag,ioStats}` | Set by the benchmark, or internal. |
| `avifEncoder::{keyframeInterval,timescale,repetitionCount,creationTime,modificationTime,extraLayerCount}` | For animations and layered files. |
| `avifEncoder::{minQuantizer*,maxQuantizer*}` | Deprecated by libavif in favour of quality. |
| `avifEncoder::{qualityAlpha,qualityGainMap}` | The photos have no alpha and no gain map. |
| `avifEncoder::{scalingMode,headerFormat,sampleTransformRecipe}` | Another picture size, or a file most readers cannot open. |
| `avifImage::{width,height,yuvRange,yuvChromaSamplePosition,yuvPlanes,yuvRowBytes,imageOwns*,alpha*,colorPrimaries,transferCharacteristics,icc,exif,xmp,clli,clap,pasp,irot,imir,transformFlags,gainMap,properties,numProperties}` | The picture and its metadata. |
| `avifRGBImage::chromaDownsampling` | Sharp conversion needs libsharpyuv, which libavif leaves out unless asked. |
| `avifRGBImage::{width,height,depth,format,chromaUpsampling,avoidLibYUV,ignoreAlpha,alphaPremultiplied,isFloat,maxThreads,pixels,rowBytes}` | The picture, and how it is read back. |
| `avifImage::{yuvFormat,matrixCoefficients}` | SVT-AV1 only encodes 4:2:0, so not a lossless file either. |
| `EbSvtAv1EncConfiguration::{enc_mode,qp,lossless,avif,tile_columns,tile_rows,level_of_parallelism,extended_crf_qindex_offset,rate_control_mode,force_key_frames,pred_structure}` | Set by libavif from speed, quality, tiles and threads. |
| `EbSvtAv1EncConfiguration::{source_*,forced_max_frame_*,encoder_bit_depth,encoder_color_format,profile,tier,level,color_primaries,transfer_characteristics,matrix_coefficients,color_range,mastering_display,content_light_level,chroma_sample_position}` | Describes the picture. |
| `EbSvtAv1EncConfiguration::{intra_*,hierarchical_levels,max_hierarchical_levels,frame_rate_*,target_bit_rate,max_bit_rate,*_section_pct,*_shoot_pct,*_buffer_*,rc_stats_buffer,pass,enable_mfmv,scene_change_detection,look_ahead_distance,recode_loop,enable_tf,enable_tf_key,tf_strength,enable_overlays,sframe_*,multiply_keyint,gop_constraint_rc,enable_dg,startup_*,rtc,qp_scale_compress_strength,max_intra_bitrate_pct,max_inter_bitrate_pct,max_managed_refs,max_allowed_consecutive_frames_skips,lambda_scale_factors,key_frame_*,use_fixed_qindex_offsets,qindex_offsets,chroma_qindex_offsets}` | Only for video. |
| `EbSvtAv1EncConfiguration::{min_qp_allowed,max_qp_allowed,use_qp_file}` | quality sets the quantizer. |
| `EbSvtAv1EncConfiguration::{superres_*,resize_*,frame_scale_evts}` | Another picture size. |
| `EbSvtAv1EncConfiguration::{enable_roi_map,fgs_table}` | Needs a file next to the photo. |
| `EbSvtAv1EncConfiguration::{use_cpu_flags,stat_report,recon_enabled,fast_decode_user_opts,padding}` | For testing the library, or internal. |

### zenavif-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `quality` | 1 to 100 | Set encoding quality (1.0 = worst, 100.0 = best/lossless) |
| `speed` | 1 to 10 | Set encoding speed (1 = slowest/best, 10 = fastest/worst) |
| `backend` | svt, ravif | Select the AV1 encoder backend explicitly. **Without this call the backend is automatic:** each encode prefers Av1Backend::Zenav1Svt and, before any work starts, falls back to Av1Backend::Zenav1Aom (with zenav1-aom-encode, stills only) |
| `lossless` | true, false | Enable/disable mathematically lossless encoding. Default: disabled. Honoured exactly or refused, never coded lossy: zenav1-svt and zenav1-aom code lossless from RGB identity planes (.color_model(EncodeColorModel::Rgb), 4:4:4) |
| `chroma` | 420, 444 | Set chroma subsampling for the encoded color image. Default is EncodeChromaSubsampling::Yuv444 (full-resolution chroma). 4:2:0 trades chroma resolution for ~25–35 % smaller files on photographic content. |
| `color` | ycbcr, rgb | Set the internal color model YCbCr (default) produces smaller files. RGB may be better for lossless. |
| `bit_depth` | 8, 10 | Set the output bit depth |
| `range` | full, limited | Set pixel value range for AV1 encoding. Default is full range. Use limited/narrow range for broadcast content that already uses studio levels (16–235 for 8-bit, 64–940 for 10-bit). |
| `tune` | vq, psnr, ssim, still-image, ms-ssim | Select the rate-distortion target. |
| `sharpness` | -7 to 7 | Loop-filter sharpness, -7..=7 (clamped), as in SVT-AV1's --sharpness. Behaves as a set of discrete switches rather than a smooth dial; negative values favor smoothing. |
| `variance_boost` | 0 to 4 | Variance boost (adaptive quantization): lower the quantizer on low-contrast superblocks. None turns it off; Some(strength) turns it on at strength 1..=4 (clamped). Strengths 3 and 4 code the same. |
| `variance_octile` | 1 to 8 | How much of a superblock must be low-contrast before variance boost applies, in eighths, 1..=8 (clamped; upstream recommends 4–7). |
| `quantization_matrices` | true, false | Quantization matrices. None turns them off; Some((min, max)) turns them on with levels 0..=15 (clamped, 15 = flat), applied to luma and chroma alike. Levels are ordered so that min <= max. |
| `ac_bias` | 0 to 8 | Bias rate-distortion decisions toward retaining high-frequency texture and grain, 0.0..=8.0 (clamped; non-finite values select 0.0). |
| `screen_content` | true, false | Screen-content tools (palette and intra block copy). None lets the speed preset decide; Some(true) forces anti-alias-aware detection on, which is decisive on text and UI; Some(false) turns them off. |
| `qm` | true, false | Enable/disable AV1 quantization matrices (imazen/rav1e fork). QM applies frequency-dependent quantization weights for ~10% BD-rate improvement. Default: enabled. |
| `vaq_strength` | 0 to 4 | Enable/disable variance adaptive quantization (imazen/rav1e fork). Allocates more bits to smooth regions, fewer to textured regions. Default: enabled, strength 0.5. |
| `still_image_tuning` | true, false | Enable/disable **zenravif's** still-image tuning (imazen/rav1e fork). Uses perceptual distortion metric with reduced CDEF/deblock for detail preservation. |
| `seg_boost` | 0.5 to 4 | Set segmentation boost power. 1.0 = off, >1.0 widens per-segment QP deltas. None = leave at zenravif default (1.0). |
| `cdef` | true, false | Override CDEF on/off (None = use speed preset default). |
| `rdo_tx_decision` | true, false | Override RDO transform-decision search at speed ≥ 6. None (default) follows the speed preset: speed 6+ disables RDO TX decision entirely (intra blocks use DCT-DCT only). Some(true) forces a full per-block TX-type search; Some(false) |
| `sgr_full` | true, false | Override SGR self-guided restoration to Full (16 parameter sets) vs Reduced (8 sets at speed ≥5). None = use speed preset. |
| `lru_on_skip` | true, false | Override searching loop restoration on skip blocks. None = preset. |
| `segmentation_complex` | true, false | Override segmentation Complex (k-means) vs Simple. None = preset. |
| `encode_bottomup` | true, false | Override bottom-up partition search (vs top-down at speed ≥4). None = preset. |
| `trellis` | true, false | Override trellis quantization (Viterbi DP coefficient optimization). None = leave at zenravif default (off). |

### zenavif-decode

| Setting | Values | What it does |
| --- | --- | --- |
| `planes` | true, false |  |

Left out of zenavif:

| Upstream | Why |
| --- | --- |
| `DecoderConfig::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `EncoderConfig::threads` | Set by the benchmark. |
| `EncoderConfig::alpha_*` | The photos are opaque. |
| `EncoderConfig::{color_primaries,content_light_level,exif,icc_profile,mastering_display,matrix_coefficients,mirror,rotation,transfer_characteristics,xmp}` | Describes the picture. |
| `EncoderConfig::with_gain_map*` | For HDR. |
| `EncoderConfig::still_image_preset` | The same as qm, vaq_strength and still_image_tuning together. |
| `EncoderConfig::with_{fast_tier_budgets,palette_preference,sb_q_scale}` | Hidden from its documentation, and has no effect yet. |
| `EncoderConfig::with_{internal_params,svt_params}` | Behind a private Cargo feature. |
| `EncoderConfig::with_svt_film_grain` | Removes noise and adds an imitation when decoding, which no metric here can judge. |

## JPEG XL

### gamut-jxl-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `distance` | 0 to 25 | Creates an encoder that produces a **lossy** stream at the given Butteraugli Distance (1.0 = visually lossless; larger = smaller file, lower quality). |
| `effort` | 1 to 10 | Sets the Effort (speed/density trade-off). Returns the updated encoder for chaining. |
| `modular` | -1, 0, 1 | Sets the ModularMode (which coding tool libjxl uses, or ModularMode::Auto to let it choose). Returns the updated encoder for chaining. |
| `decoding_speed` | 0, 1, 2, 3, 4 | Sets the decoding-speed tier (DECODING_SPEED). Returns the updated settings. |
| `resampling` | 1, 2, 4, 8 | Sets how far the image is downsampled before compression (RESAMPLING, cjxl --resampling). Returns the updated settings. An alpha channel is downsampled with the colour. |
| `photon_noise` | 0 to 102400 | Sets photon-noise synthesis at the given ISO-like strength (PHOTON_NOISE, cjxl --photon_noise_iso). Returns the updated settings. |
| `noise` | 0, 1 | Sets adaptive noise generation (NOISE): libjxl estimates the image's own noise and has the decoder synthesize it. Returns the updated settings. libjxl recommends with_photon_noise_iso over this one. |
| `dots` | 0, 1 | Sets dots generation (DOTS): small bright or dark spots coded apart from the image. Returns the updated settings. libjxl looks for dots only in an image it found no [patches](Self::with_patches) |
| `patches` | 0, 1 | Sets patches generation (PATCHES): repeated shapes such as glyphs coded once and reused. Returns the updated settings. |
| `epf` | 0, 1, 2, 3 | Sets the strength of the decoder's edge-preserving filter (EPF, cjxl --epf). Returns the updated settings. The filter changes decoded samples, so any level above EdgePreservingFilter::Off on a [lossless](crate::JxlEncoder::lossless) |
| `gaborish` | 0, 1 | Sets the gaborish filter (GABORISH, cjxl --gaborish), a mild decoder-side blur the encoder sharpens against. Returns the updated settings. The blur changes decoded samples, so On for a [lossless](crate::JxlEncoder::lossless) |
| `group_order` | 0, 1 | Sets the order groups are stored in (GROUP_ORDER, cjxl --group_order). Returns the updated settings. A frame that fits in one group has no order to choose, so the setting changes nothing there. |
| `responsive` | 0, 1 | Sets progressive (responsive) Modular encoding (RESPONSIVE). Returns the updated settings. |
| `progressive_ac` | 0, 1 | Sets the spectral AC progression (PROGRESSIVE_AC). Returns the updated settings. |
| `qprogressive_ac` | 0, 1 | Sets the quantization AC progression (QPROGRESSIVE_AC). Returns the updated settings. |
| `progressive_dc` | 0, 1, 2 | Sets the lower-resolution DC passes (PROGRESSIVE_DC). Returns the updated settings. |
| `modular_color_space` | 0 to 41 | Sets the reversible colour transform applied to the whole Modular frame, as a JPEG XL RCT index 0..=41: 0 is none and 6 is YCoCg (MODULAR_COLOR_SPACE, cjxl --modular_colorspace). Returns the updated settings. |
| `modular_group_size` | 0, 1, 2, 3 | Sets the group size of a Modular frame (MODULAR_GROUP_SIZE, cjxl --modular_group_size). Returns the updated settings. |
| `modular_predictor` | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 | Sets the predictor of Modular coding (MODULAR_PREDICTOR, cjxl --modular_predictor). Returns the updated settings. |
| `modular_ma_tree_learning_percent` | 0 to 100 | Sets the share of pixels Modular coding learns its MA (context) trees from, as a percentage 0.0..=100.0 (MODULAR_MA_TREE_LEARNING_PERCENT, cjxl --iterations). Returns the updated settings. |
| `modular_nb_prev_channels` | 0 to 11 | Sets how many previous channels Modular coding may use as context, 0..=11 (MODULAR_NB_PREV_CHANNELS, cjxl --modular_nb_prev_channels). Returns the updated settings. |

Left out of gamut-jxl:

| Upstream | Why |
| --- | --- |
| `JxlDecoder::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |
| `JxlEncoder::with_{backend,frame_settings}` | Set by the benchmark. |
| `JxlEncoder::with_{bit_depth,color,container,exif,icc_profile,orientation,xmp}` | Describes the picture. |
| `{JxlEncoder::with_alpha_distance,FrameSettings::with_keep_invisible}` | The photos are opaque. |
| `FrameSettings::with_{brotli_effort,jpeg_compress_boxes}` | Only for metadata and for repacking JPEG files. |
| `FrameSettings::with_group_order_center_*` | The centre is the middle of the picture unless set. |

### gamut-meridian-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `distance` | 0.5 to 2 | The Butteraugli distances this encoder codes. |

### jixel-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `distance` | 0 to 25 | Convenience builder with the given butteraugli distance and otherwise default settings (sRGB primaries, linear transfer). Positive, finite lossy distance, clamped to a minimum of 0.05. Ignored when lossless is true. |
| `effort` | 1, 2, 3, 4, 5, 6, 7 | Select the encode-speed/density tradeoff (see Speed). Speed::Slow and Speed::ExtraSlow also turn on EncodeConfig::patches, EncodeConfig::glyph_templates, EncodeConfig::patch_epf, EncodeConfig::vector_layers and EncodeConfig::crop_frames |
| `arbiter` | ssimulacra2, cvvdp | Select the metric the lossy encoder tunes for (see Arbiter). Metric the lossy encoder tunes for (see Arbiter). Default Arbiter::Ssimulacra2. |
| `decoding_speed` | fastest, fast, slow | Select the lossless decode-speed/density tradeoff (see DecodingSpeed). Decode-speed/density tradeoff for lossless encoding (see DecodingSpeed). Ignored for lossy. |
| `coding_transform` | xyb, ycbcr, rgb | Code lossy frames in transform (see CodingTransform). Color transform of lossy frames (see CodingTransform). |
| `grain` | off, auto | Decoder-side grain synthesis (see EncodeConfig::grain). Decoder-side grain synthesis over lossy VarDCT frames (see Grain). The decoder adds fine high-passed noise scaled per intensity; the frame carries only the 8-point strength table. |
| `learned_rate` | true, false | Price VarDCT transform candidates by the image's own coefficient statistics (see EncodeConfig::learned_rate). Choose VarDCT transforms by what each candidate costs under the image's own coefficient statistics instead of a fixed rate model. |
| `lossy_modular` | off, auto, force | Select the lossy encoding arm (see LossyModular). Lossy encoding arm selection (see LossyModular). Default Off. |
| `modular_vertical_first` | true, false | Start the shared XYB Squeeze pyramid vertically when forcing lossy Modular. See [EncodeConfig::modular_vertical_first]. Start the shared Squeeze pyramid vertically in XYB frames encoded with [LossyModular::Force]. |
| `near_lossless` | 0 to 255 | Bound the per-channel error of a lossless encode (see EncodeConfig::near_lossless). Near-lossless bound for lossless encodes: the maximum absolute error per channel, in input code values. 0 (default) keeps every sample exact. |
| `progressive` | true, false | Enable progressive lossless. Only effective when lossless. If true (and lossless), use the progressive Squeeze transform: a low-res preview that refines to bit-exact. Works at any size (single- and multi-group) and with alpha. |
| `progressive_passes` | 1 to 4 | Number of VarDCT passes for **lossy** progressive encoding. None falls back to progressive (2 passes if set, else 1). Some(1) = single pass; Some(n) |
| `progressive_dc` | true, false | Code the lossy DC as a progressive DC frame (see EncodeConfig::progressive_dc). |
| `progressive_dc_levels` | 1 to 16 | Limit the progressive DC frame to its levels finest squeeze levels (see EncodeConfig::progressive_dc_levels). Squeeze levels of the progressive DC frame, finest first; each level halves the preview resolution. None (default) |
| `group_order` | scanline, center-first, diagonals | Store the lossy VarDCT groups in order (see GroupOrder). Codestream order of the lossy VarDCT groups (see GroupOrder). Default GroupOrder::Scanline. |

Left out of jixel:

| Upstream | Why |
| --- | --- |
| `EncodeConfig::with_num_threads` | Set by the benchmark. |
| `EncodeConfig::with_quality` | Another scale for distance. |
| `EncodeConfig::progressive_shifts` | progressive_passes chooses them. |
| `EncodeConfig::with_{alpha_distance,fill_invisible,function_fields*}` | The photos are opaque. |
| `EncodeConfig::with_{brotli_compression,color_encoding,exif,gain_map,icc_profile,intensity_target,linear_below,min_nits,orientation,relative_to_max_display,xmp}` | Describes the picture. |
| `EncodeConfig::with_{dots,edge_splines,ink_layer,splines,vector_layers}` | Experimental, says jixel. |
| `EncodeConfig::with_{crop_frames,glyph_templates,lossless_*_region_policy,patch_epf,patches,upsampling}` | For screenshots, text and pixel art. jixel says photos have none of what they look for. |

Left out of jxl-oxide:

| Upstream | Why |
| --- | --- |
| `JxlImage::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

Left out of jxl-rs:

| Upstream | Why |
| --- | --- |
| `JxlDecoderOptions::*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

### libjxl-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `distance` | 0 to 25 |  |
| `effort` | 1 to 10 | Sets encoder effort/speed level without affecting decoding speed. Valid values are, from faster to slower speed: 1:lightning 2:thunder 3:falcon 4:cheetah 5:hare 6:wombat 7:squirrel 8:kitten 9:tortoise 10:glacier. Default: squirrel (7). |
| `decoding_speed` | 0 to 4 | Sets the decoding speed tier for the provided options. Minimum is 0 (slowest to decode, best quality/density), and maximum is 4 (fastest to decode, at the cost of some quality/density). Default is 0. |
| `resampling` | -1 to 8 | Sets resampling option. If enabled, the image is downsampled before compression, and upsampled to original size in the decoder. |
| `photon_noise` | 0 to 102400 | Adds noise to the image emulating photographic film noise, the higher the given number, the grainier the image will be. As an example, a value of 100 gives low noise whereas a value of 3200 gives a lot of noise. The default value is 0. |
| `dots` | -1 to 1 | Enables or disables dots generation. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable. |
| `patches` | -1 to 1 | Enables or disables patches generation. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable. |
| `epf` | -1 to 3 | Edge preserving filter level, -1 to 3. Use -1 for the default (encoder chooses), 0 to 3 to set a strength. |
| `gaborish` | -1 to 1 | Enables or disables the gaborish filter. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable. |
| `modular` | -1 to 1 | Enables modular encoding. Use -1 for default (encoder chooses), 0 to enforce VarDCT mode (e.g. for photographic images), 1 to enforce modular mode (e.g. for lossless images). |
| `group_order` | -1 to 1 | Determines the order in which 256x256 regions are stored in the codestream for progressive rendering. Use -1 for the encoder default, 0 for scanline order, 1 for center-first order. |
| `responsive` | -1 to 1 | Enables or disables progressive encoding for modular mode. Use -1 for the encoder default, 0 to disable, 1 to enable. |
| `progressive_ac` | -1 to 1 | Set the progressive mode for the AC coefficients of VarDCT, using spectral progression from the DCT coefficients. Use -1 for the encoder default, 0 to disable, 1 to enable. |
| `qprogressive_ac` | -1 to 1 | Set the progressive mode for the AC coefficients of VarDCT, using quantization of the least significant bits. Use -1 for the encoder default, 0 to disable, 1 to enable. |
| `progressive_dc` | -1 to 2 | Set the progressive mode using lower-resolution DC images for VarDCT. Use -1 for the encoder default, 0 to disable, 1 to have an extra 64x64 lower resolution pass, 2 to have a 512x512 and 64x64 lower resolution pass. |
| `channel_colors_global_percent` | -1 to 100 | Use Global channel palette if the amount of colors is smaller than this percentage of range. Use 0-100 to set an explicit percentage, -1 to use the encoder default. Used for modular encoding. |
| `channel_colors_group_percent` | -1 to 100 | Use Local (per-group) channel palette if the amount of colors is smaller than this percentage of range. Use 0-100 to set an explicit percentage, -1 to use the encoder default. Used for modular encoding. |
| `palette_colors` | -1 to 70913 | Use color palette if amount of colors is smaller than or equal to this amount, or -1 to use the encoder default. Used for modular encoding. |
| `lossy_palette` | -1 to 1 | Enables or disables delta palette. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable. Used in modular mode. |
| `color_transform` | -1 to 2 | Color transform for internal encoding: -1 = default, 0=XYB, 1=none (RGB), 2=YCbCr. The XYB setting performs the forward XYB transform. |
| `modular_color_space` | -1 to 41 | Reversible color transform for modular encoding: -1=default, 0-41=RCT index, e.g. index 0 = none, index 6 = YCoCg. If this option is set to a non-default value, the RCT will be globally applied to the whole frame. |
| `modular_group_size` | -1 to 3 | Group size for modular encoding: -1=default, 0=128, 1=256, 2=512, 3=1024. |
| `modular_predictor` | -1 to 15 | Predictor for modular encoding. -1 = default, 0=zero, 1=left, 2=top, 3=avg0, 4=select, 5=gradient, 6=weighted, 7=topright, 8=topleft, 9=leftleft, 10=avg1, 11=avg2, 12=avg3, 13=toptop predictive average 14=mix 5 and 6, 15=mix everything. |
| `modular_ma_tree_learning_percent` | -1 to 1000 | Fraction of pixels used to learn MA trees as a percentage. -1 = default, 0 = no MA and fast decode, 50 = default value, 100 = all, values above 100 are also permitted. Higher values use more encoder memory. |
| `modular_nb_prev_channels` | -1 to 11 | Number of extra (previous-channel) MA tree properties to use. -1 = default, 0-11 = valid values. |
| `buffering` | -1 to 3 | Control what kind of input buffering is used, when using chunked image frames. When using streaming input the encoder minimizes memory usage, potentially at a cost in compression density (though not necessarily). |
| `disable_perceptual_heuristics` | 0 to 1 | Disable perceptual optimizations. 0 = optimizations enabled (default), 1 = optimizations disabled. |

Left out of libjxl:

| Upstream | Why |
| --- | --- |
| `JXL_ENC_FRAME_SETTING_{EXTRA_CHANNEL_RESAMPLING,KEEP_INVISIBLE,STRIP_ALPHA}` | The photos are opaque. |
| `JXL_ENC_FRAME_SETTING_{JPEG_*,BROTLI_EFFORT}` | Only for repacking JPEG files, and metadata. |
| `JXL_ENC_FRAME_SETTING_ALREADY_DOWNSAMPLED` | Describes the picture. |
| `JXL_ENC_FRAME_SETTING_NOISE` | The library says to use photon noise instead. |
| `JXL_ENC_FRAME_SETTING_GROUP_ORDER_CENTER_*` | Only picks which part of a photo loads first. |
| `JXL_ENC_FRAME_SETTING_{USE_FULL_IMAGE_HEURISTICS,OUTPUT_MODE}` | For testing the library, and for writing in pieces. |
| `JXL_ENC_FRAME_{INDEX_BOX,SETTING_FILL_ENUM}` | Not a setting for a single picture. |
| `JxlEncoderSet{BasicInfo,Cms,ColorEncoding,ICCProfile,CodestreamLevel,ExtraChannel*,FrameBitDepth,FrameHeader,FrameName,UpsamplingMode}` | Describes the picture. |
| `JxlEncoderSet{DebugImageCallback,OutputProcessor,ParallelRunner}` | How the program calls the library. |
| `JxlEncoderSetFrameLossless` | Set by distance 0. |
| `JxlDecoderSet*` | Decoders return the whole picture at its size, without shortcuts that change pixels. |

### zenjxl-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `distance` | 0.01 to 25 | Create with butteraugli distance (1.0 = high quality). Default effort 7. |
| `effort` | 1 to 13 | Set effort level (1–12). Higher effort = slower, better compression. |
| `mode` | reference, experimental | Set encoder mode (default: EncoderMode::Reference). Reference matches libjxl's algorithm choices for comparable output. Experimental enables encoder-specific improvements. |
| `strategy` | libjxl, lean-faster, zenjxl, aggressive | W44-128 (Chunk B) — set the encoder compatibility / improvements bundle. Default EncoderStrategy::Zenjxl reproduces what we ship today (every per-image content gate auto-fires per its documented discriminator). |
| `tuning` | standard, balanced, butteraugli, ssim2, zensim, cvvdp | Select a perceptual rate-distortion tuning target for lossy encoding. Defaults to LossyTuning::Standard. Order-independent with Self::with_effort and Self::with_strategy. |
| `epf_level` | -1 to 3 | Override the edge-preserving filter (EPF) iteration count. Mirrors libjxl cjxl --epf -1..3 and the JXL_ENC_FRAME_SETTING_EPF C API knob (enc_frame.cc:284-285). |
| `noise` | true, false | Enable/disable content-estimated noise synthesis (default: false). When true, the encoder scans flat XYB patches, fits an 8-point noise LUT via SCG optimisation, and emits a noise header. |
| `photon_noise_iso` | 0 to 100000 | Synthesise noise from an ISO value (matches libjxl --photon_noise=ISO). |
| `denoise` | true, false | Enable/disable Wiener denoising pre-filter (default: false). Implies noise. |
| `dot_detection` | true, false | Enable libjxl-style **dot detection** (refs #19). Default true, mirroring libjxl's Override::kDefault semantics for --dots (tools/cjxl_main.cc:363-367 + enc_patch_dictionary.cc:632-643). |
| `resampling` | 1, 2, 4, 8 | Set the decoder upsampling factor (refs #12). factor must be one of 1, 2, 4, or 8 (the JPEG XL spec's permitted values). Any other value is silently clamped to 1 (a future revision may surface a ValidationError). Default 1 (no resampling). |
| `auto_resampling` | true, false | Pin libjxl's auto-resample-at-d≥10 rule on or off (refs #12, #101). |
| `faster_decoding` | 0 to 4 | Bias the VarDCT encode toward simpler bitstreams that decode faster, at the cost of compression. Mirrors libjxl cjxl --faster_decoding 0..4 (cparams.decoding_speed_tier[libjxl-cparams]). Values are clamped to 0..=MAX_FASTER_DECODING. |
| `progressive` | single, spectral, quantized-ac | Set progressive encoding mode (default: ProgressiveMode::Single). Progressive encoding splits AC coefficients across multiple passes, allowing decoders to render coarse previews before the full file is received. |
| `progressive_dc` | 0 to 2 | Explicit progressive_dc level. Mirrors libjxl cjxl --progressive_dc 0..2. - 0: no progressive DC (default). - 1: one LfFrame ahead of the main VarDCT frame (same as Self::with_lf_frame(true)). - 2: two nested LfFrames (libjxl path |
| `center_first` | true, false | Reorder AC groups in the multi-group TOC by concentric-square distance from the image center (closes #14). |

### zenjxl-lossless-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `effort` | 1 to 13 | Set effort level (1–12). Higher effort = slower, better compression. |
| `mode` | reference, experimental | Set encoder mode (default: EncoderMode::Reference). Reference matches libjxl's algorithm choices for comparable output. Experimental enables encoder-specific improvements. |
| `strategy` | libjxl, lean-faster, zenjxl, aggressive | Select the divergence bundle for this lossless encode. Zen strategies retain cost-based tree self-repair and the large-image tree-bucket reduction. |
| `sectioned_trees` | auto, off, on, hybrid | Sectioned local-tree mode selection — see SectionedTrees. Additive knob (imazen/jxl-encoder#96); Auto is the default and keeps ordinary encodes byte-identical. |
| `faster_decoding` | 0 to 4 | Bias the modular encode toward simpler bitstreams that decode faster, at the cost of compression. Mirrors libjxl cjxl --faster_decoding 0..4 (cparams.decoding_speed_tier[libjxl-cparams]). Values are clamped to 0..=MAX_FASTER_DECODING. |
| `fast_decode` | true, false | Shape the bitstream for the fastest lossless *decoding*. Every channel is coded with one fixed Gradient predictor and no MA tree, using prefix (Huffman) codes without LZ77, patches or squeeze. |
| `group_size` | 0 to 3 | Sets the modular group-size knob (libjxl cjxl -g 0..3, cparams.modular_group_size_shift[libjxl-cparams]). |
| `squeeze` | true, false | Enable/disable squeeze (Haar wavelet) transform (default: false). Squeeze is disabled by default because tree learning provides better compression on both photos and screenshots. Squeeze can still be enabled via .with_squeeze(true) |
| `tree_sample_fraction` | 0 to 1 | Override the tree-learning pixel sampling fraction (refs #23). Tree learning at e7 walks a fraction of the image's pixels to build the per-context histogram used for split selection. |
| `predictor` | 0 to 15 | Force a fixed modular predictor (CLI passthrough — mirrors libjxl cjxl -P / --modular_predictor). None (default) lets the MA tree learner pick. Some(n) |
| `palette_colors` | 0 to 70913 | Override the palette-transform colour cap (CLI passthrough — mirrors libjxl cjxl --modular_palette_colors). None (default) keeps the built-in crate::modular::palette::MAX_PALETTE_COLORS (1024). Some(0) disables palette detection. Some(n) |
| `lossy_palette` | true, false | Enable/disable lossy delta palette (default: false). When enabled, uses quantized palette with delta entries and error diffusion for near-lossless encoding. |

Left out of zenjxl:

| Upstream | Why |
| --- | --- |
| `{LosslessConfig,LossyConfig}::with_{ans,internal_params,lz77,lz77_method,patches}` | Hidden from its documentation. |
| `LosslessConfig::with_{small_image_fallback_override,smart_fanout,tree_learning}` | Hidden from its documentation. |
| `LossyConfig::with_{adaptive_gaborish,auto_splines,butteraugli_iters,cvvdp_bytes_tighten,error_diffusion,force_strategy,gaborish,max_strategy_size,original_distance}` | Hidden from its documentation. |
| `LossyConfig::with_{perceptual_optimizations,perceptual_target_score,pixel_domain_loss,quant_ac_rescale,ssim2_iters,strategy_overrides,zensim_iters}` | Hidden from its documentation. |
| `{LosslessConfig,LossyConfig}::with_threads` | Set by the benchmark. |
| `LosslessConfig::with_limits` | Limits. |
| `LosslessConfig::with_modular_{channel_colors_*,nb_prev_channels}` | Stored but not used yet, says jxl-encoder. |
| `{LosslessConfig,LossyConfig}::with_auto_delta_frames` | For animations. |
| `{LosslessConfig,LossyConfig}::with_buffering` | Has no effect yet, says jxl-encoder. |
| `{LosslessConfig,LossyConfig}::with_container_mode` | Only changes the box around the picture. |
| `{LosslessConfig,LossyConfig}::with_keep_invisible` | The photos are opaque. |
| `LossyConfig::with_{alpha_*,simplify_invisible}` | The photos are opaque. |
| `LosslessConfig::with_force_rct` | One of 42 transforms, which the effort setting otherwise searches. |
| `LossyConfig::with_already_downsampled` | The photos are not. |
| `LossyConfig::with_{center_x,center_y,group_order,lf_frame}` | Only the order of the data, or the same as center_first and progressive_dc. |
| `LossyConfig::with_canonicalize_input` | For pictures with a uniform alpha channel or equal colour channels. |
| `LossyConfig::with_chroma_subsampling` | For recompressing JPEG files. |
| `LossyConfig::with_{hdr_loss,target_display}` | For HDR, or for a metric that is not in this build. |
| `LossyConfig::with_{perceptual_device,perceptual_metric}` | Needs metrics that zenjxl does not offer a Cargo feature for. |
| `LossyConfig::with_{knobs,manual_noise_lut,splines,content_class}` | Has to be computed for each picture. |
| `LossyConfig::with_non_finite_action` | The photos have none. |
| `LossyConfig::{with,without}_salience_*` | Needs a Cargo feature that zenjxl does not offer. |
| `LossyConfig::with_upsampling_mode` | Not written to the file yet, says jxl-encoder. |

### zune-jpegxl-encode

| Setting | Values | What it does |
| --- | --- | --- |
| `effort` | 0 to 127 |  |

Left out of zune-jpegxl:

| Upstream | Why |
| --- | --- |
| `EncoderOptions::set_num_threads` | Set by the benchmark. |
| `EncoderOptions::set_{width,height,colorspace,depth,intensity_target,strip_metadata}` | Describes the picture. |
| `EncoderOptions::set_{gif_*,jpeg_*,png_*}` | For the other formats. |
| `EncoderOptions::set_quality` | Not used, the encoder is lossless. |

Nothing to set: `gamut-jxl-decode`, `jxl-oxide-decode`, `jxl-rs-decode`, `libjxl-decode`, `zenjxl-decode`.
