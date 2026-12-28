// Settings of a codec, declared once in the adapter as a table.
#pragma once

#include <cctype>
#include <cmath>
#include <cstdlib>
#include <functional>
#include <map>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

inline void require(bool ok, const std::string &message) {
  if (!ok) throw std::runtime_error(message);
}

/// What `--describe` says about one setting. Must print the same JSON as
/// `Setting` in harness/rust/src/settings.rs.
struct Description {
  std::string name;
  std::string kind;  // int, float, bool or choice
  std::optional<double> min, max;
  std::vector<std::string> choices;
  std::string upstream;  // the library's names for it, as in upstream.lock
};

template <class T>
struct Unwrapped {
  using type = T;
};
template <class T>
struct Unwrapped<std::optional<T>> {
  using type = T;
};

/// The settings of a codec, held in `S`. A member is either a field of the
/// library's own config struct, or a std::optional that stays empty when the
/// setting is not given, which keeps the library's default.
///
/// Each setting names what it controls in the library ("upstream:..."), so
/// upstream-lock can tell what a new library version affects.
template <class S>
class SettingList {
 public:
  template <class Owner, class T>
  void number(const char *name, const char *upstream, T Owner::*member,
              double low, double high) {
    number_with<typename Unwrapped<T>::type>(
        name, upstream, low, high,
        [member](S &s, auto value) { s.*member = value; });
  }

  /// A number that is not simply stored, but passed to `apply`.
  template <class T>
  void number_with(const char *name, const char *upstream, double low,
                   double high, std::function<void(S &, T)> apply) {
    constexpr bool whole = std::is_integral_v<T>;
    const std::string kind = whole ? "int" : "float";
    add({name, kind, low, high, {}, upstream}, [=](S &s,
                                                   const std::string &text) {
      char *end = nullptr;
      const double value = std::strtod(text.c_str(), &end);
      const bool valid = !text.empty() && !std::isspace(text[0]) &&
                         *end == '\0' && std::isfinite(value) &&
                         (!whole || value == std::trunc(value));
      require(valid,
              std::string(name) + "=" + text + " is not a valid " + kind);
      std::ostringstream range;
      range << name << "=" << text << " is outside " << low << " to " << high;
      require(value >= low && value <= high, range.str());
      apply(s, static_cast<T>(value));
    });
  }

  template <class Owner, class T>
  void flag(const char *name, const char *upstream, T Owner::*member) {
    add({name, "bool", {}, {}, {}, upstream},
        [=](S &s, const std::string &text) {
          require(text == "true" || text == "false",
                  std::string(name) + "=" + text + " is not a valid bool");
          s.*member = text == "true";
        });
  }

  template <class Owner, class T>
  void choice(
      const char *name, const char *upstream, T Owner::*member,
      std::vector<std::pair<std::string, typename Unwrapped<T>::type>> values) {
    choice_with<typename Unwrapped<T>::type>(
        name, upstream, std::move(values),
        [member](S &s, auto value) { s.*member = value; });
  }

  /// A choice that is not simply stored, but passed to `apply`.
  template <class T>
  void choice_with(const char *name, const char *upstream,
                   std::vector<std::pair<std::string, T>> values,
                   std::function<void(S &, T)> apply) {
    std::vector<std::string> words;
    std::string list;
    for (const auto &[word, value] : values) {
      list += (words.empty() ? "" : ", ") + word;
      words.push_back(word);
    }
    add({name, "choice", {}, {}, words, upstream},
        [=](S &s, const std::string &text) {
          for (const auto &[word, value] : values) {
            if (word == text) return apply(s, value);
          }
          require(false,
                  std::string(name) + "=" + text + " is not one of " + list);
        });
  }

  /// `params` are `key=value`. They are applied in the order of the table, so a
  /// preset can come first. Unknown names and values that do not fit are
  /// errors.
  S parse(const std::vector<std::string> &params) const {
    std::map<std::string, std::string> given;
    for (const std::string &param : params) {
      const size_t equals = param.find('=');
      require(equals != std::string::npos,
              "expected --param key=value, got " + param);
      const std::string name = param.substr(0, equals);
      require(given.emplace(name, param.substr(equals + 1)).second,
              name + " is given twice");
    }
    S settings;
    for (const auto &[description, apply] : entries_) {
      const auto found = given.find(description.name);
      if (found == given.end()) continue;
      apply(settings, found->second);
      given.erase(found);
    }
    if (!given.empty()) {
      require(false, "there is no setting called " + given.begin()->first);
    }
    return settings;
  }

  /// The contract with bench_lib/catalog/review.py.
  std::string json() const {
    std::ostringstream out;
    out << "{\"contract\":1,\"settings\":[";
    const char *comma = "";
    for (const auto &entry : entries_) {
      const Description &d = entry.first;
      std::istringstream names(d.upstream);
      std::vector<std::string> upstream;
      for (std::string word; names >> word;) {
        const std::string prefix = "upstream:";
        if (word.rfind(prefix, 0) == 0) word = word.substr(prefix.size());
        upstream.push_back(word);
      }
      out << comma << "{\"choices\":" << list(d.choices) << ",\"kind\":\""
          << d.kind << "\",\"max\":" << number_or_null(d.max)
          << ",\"min\":" << number_or_null(d.min) << ",\"name\":\"" << d.name
          << "\",\"upstream\":" << list(upstream) << "}";
      comma = ",";
    }
    out << "]}";
    return out.str();
  }

 private:
  using Apply = std::function<void(S &, const std::string &)>;

  void add(Description description, Apply apply) {
    entries_.emplace_back(std::move(description), std::move(apply));
  }

  static std::string number_or_null(const std::optional<double> &value) {
    if (!value) return "null";
    std::ostringstream out;
    out.precision(15);
    out << *value;
    return out.str();
  }

  static std::string list(const std::vector<std::string> &words) {
    std::string out = "[";
    for (const auto &word : words) {
      out += (out.size() > 1 ? ",\"" : "\"") + word + "\"";
    }
    return out + "]";
  }

  std::vector<std::pair<Description, Apply>> entries_;
};

/// For a codec without any.
struct NoSettings {
  static SettingList<NoSettings> list() { return {}; }
};
