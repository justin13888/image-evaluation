#include <webp/encode.h>

#include "harness.hpp"

struct Settings : WebPConfig {
  Settings() { require(WebPConfigInit(this), "WebPConfigInit failed"); }

  static SettingList<Settings> list() {
    using C = WebPConfig;
    SettingList<Settings> s;
    // First, because it also sets others below.
    s.choice_with<WebPPreset>(
        "preset", "upstream:WebPPreset",
        {{"default", WEBP_PRESET_DEFAULT},
         {"picture", WEBP_PRESET_PICTURE},
         {"photo", WEBP_PRESET_PHOTO},
         {"drawing", WEBP_PRESET_DRAWING},
         {"icon", WEBP_PRESET_ICON},
         {"text", WEBP_PRESET_TEXT}},
        [](Settings &settings, WebPPreset preset) {
          // It sets everything, so keep the quality it already has.
          require(WebPConfigPreset(&settings, preset, settings.quality),
                  "WebPConfigPreset failed");
        });
    s.number("quality", "upstream:WebPConfig::quality", &C::quality, 0, 100);
    s.flag("lossless", "upstream:WebPConfig::lossless", &C::lossless);
    s.number("method", "upstream:WebPConfig::method", &C::method, 0, 6);
    s.choice("image_hint", "upstream:WebPConfig::image_hint", &C::image_hint,
             {{"default", WEBP_HINT_DEFAULT},
              {"picture", WEBP_HINT_PICTURE},
              {"photo", WEBP_HINT_PHOTO},
              {"graph", WEBP_HINT_GRAPH}});
    s.number("target_size", "upstream:WebPConfig::target_size", &C::target_size,
             0, 1 << 30);
    s.number("target_psnr", "upstream:WebPConfig::target_PSNR", &C::target_PSNR,
             0, 99);
    s.number("segments", "upstream:WebPConfig::segments", &C::segments, 1, 4);
    s.number("sns_strength", "upstream:WebPConfig::sns_strength",
             &C::sns_strength, 0, 100);
    s.number("filter_strength", "upstream:WebPConfig::filter_strength",
             &C::filter_strength, 0, 100);
    s.number("filter_sharpness", "upstream:WebPConfig::filter_sharpness",
             &C::filter_sharpness, 0, 7);
    s.number("filter_type", "upstream:WebPConfig::filter_type", &C::filter_type,
             0, 1);
    s.flag("autofilter", "upstream:WebPConfig::autofilter", &C::autofilter);
    s.number("passes", "upstream:WebPConfig::pass", &C::pass, 1, 10);
    s.number("preprocessing", "upstream:WebPConfig::preprocessing",
             &C::preprocessing, 0, 7);
    s.number("partitions", "upstream:WebPConfig::partitions", &C::partitions, 0,
             3);
    s.number("partition_limit", "upstream:WebPConfig::partition_limit",
             &C::partition_limit, 0, 100);
    s.flag("low_memory", "upstream:WebPConfig::low_memory", &C::low_memory);
    s.number("near_lossless", "upstream:WebPConfig::near_lossless",
             &C::near_lossless, 0, 100);
    s.flag("sharp_yuv", "upstream:WebPConfig::use_sharp_yuv",
           &C::use_sharp_yuv);
    s.number("qmin", "upstream:WebPConfig::qmin", &C::qmin, 0, 100);
    s.number("qmax", "upstream:WebPConfig::qmax", &C::qmax, 0, 100);
    return s;
  }
};

struct LibwebpEncoder {
  using Settings = ::Settings;
  Rgb photo;
  Settings config;

  LibwebpEncoder(const std::string &input, const Settings &settings, int)
      : photo(read_ppm(input)), config(settings) {
    require(WebPValidateConfig(&config), "the settings do not go together");
  }

  Bytes run() {
    WebPPicture picture;
    require(WebPPictureInit(&picture), "WebPPictureInit failed");
    picture.width = photo.width;
    picture.height = photo.height;
    // As cwebp does: these start from RGB, not from YCbCr.
    picture.use_argb =
        config.lossless || config.use_sharp_yuv || config.preprocessing > 0;
    require(
        WebPPictureImportRGB(&picture, photo.pixels.data(), photo.width * 3),
        "WebPPictureImportRGB failed");
    WebPMemoryWriter writer;
    WebPMemoryWriterInit(&writer);
    picture.writer = WebPMemoryWrite;
    picture.custom_ptr = &writer;
    require(WebPEncode(&config, &picture),
            "WebPEncode failed, error " + std::to_string(picture.error_code));
    const Bytes output(writer.mem, writer.mem + writer.size);
    WebPPictureFree(&picture);
    WebPMemoryWriterClear(&writer);
    return output;
  }
};

int main(int argc, char **argv) {
  return bench_main<LibwebpEncoder>(argc, argv);
}
