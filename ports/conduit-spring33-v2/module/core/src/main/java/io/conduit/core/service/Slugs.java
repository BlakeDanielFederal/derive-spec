package io.conduit.core.service;

import java.text.Normalizer;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * Derives an article slug from its title (RULE-001), matching the slugs legacy produces: Latin-1
 * and Latin Extended-A letters are approximated in ASCII ("Straße" to "strasse", "Łódź" to "lodz"),
 * any other non-ASCII character counts as punctuation, every run of characters other than ASCII
 * letters, digits, '-' and '_' becomes one '-', repeated '-' collapse, a leading or trailing '-' is
 * dropped and the result is lower case. A title with no ASCII-mappable letters gives the empty
 * slug.
 */
public final class Slugs {

  /** Each entry is one character followed by its ASCII approximation. */
  private static final String[] APPROXIMATIONS = {
    "ÀA", "ÁA", "ÂA", "ÃA", "ÄA", "ÅA", "ÆAE", "ÇC",
    "ÈE", "ÉE", "ÊE", "ËE", "ÌI", "ÍI", "ÎI", "ÏI",
    "ÐD", "ÑN", "ÒO", "ÓO", "ÔO", "ÕO", "ÖO", "×x",
    "ØO", "ÙU", "ÚU", "ÛU", "ÜU", "ÝY", "ÞTh", "ßss",
    "àa", "áa", "âa", "ãa", "äa", "åa", "æae", "çc",
    "èe", "ée", "êe", "ëe", "ìi", "íi", "îi", "ïi",
    "ðd", "ñn", "òo", "óo", "ôo", "õo", "öo", "øo",
    "ùu", "úu", "ûu", "üu", "ýy", "þth", "ÿy", "ĀA",
    "āa", "ĂA", "ăa", "ĄA", "ąa", "ĆC", "ćc", "ĈC",
    "ĉc", "ĊC", "ċc", "ČC", "čc", "ĎD", "ďd", "ĐD",
    "đd", "ĒE", "ēe", "ĔE", "ĕe", "ĖE", "ėe", "ĘE",
    "ęe", "ĚE", "ěe", "ĜG", "ĝg", "ĞG", "ğg", "ĠG",
    "ġg", "ĢG", "ģg", "ĤH", "ĥh", "ĦH", "ħh", "ĨI",
    "ĩi", "ĪI", "īi", "ĬI", "ĭi", "ĮI", "įi", "İI",
    "ıi", "ĲIJ", "ĳij", "ĴJ", "ĵj", "ĶK", "ķk", "ĸk",
    "ĹL", "ĺl", "ĻL", "ļl", "ĽL", "ľl", "ĿL", "ŀl",
    "ŁL", "łl", "ŃN", "ńn", "ŅN", "ņn", "ŇN", "ňn",
    "ŉ'n", "ŊNG", "ŋng", "ŌO", "ōo", "ŎO", "ŏo", "ŐO",
    "őo", "ŒOE", "œoe", "ŔR", "ŕr", "ŖR", "ŗr", "ŘR",
    "řr", "ŚS", "śs", "ŜS", "ŝs", "ŞS", "şs", "ŠS",
    "šs", "ŢT", "ţt", "ŤT", "ťt", "ŦT", "ŧt", "ŨU",
    "ũu", "ŪU", "ūu", "ŬU", "ŭu", "ŮU", "ůu", "ŰU",
    "űu", "ŲU", "ųu", "ŴW", "ŵw", "ŶY", "ŷy", "ŸY",
    "ŹZ", "źz", "ŻZ", "żz", "ŽZ", "žz",
  };

  private static final Map<Character, String> ASCII = new HashMap<>();

  static {
    for (String entry : APPROXIMATIONS) {
      ASCII.put(entry.charAt(0), entry.substring(1));
    }
  }

  private static final Pattern SEPARATORS = Pattern.compile("[^A-Za-z0-9_-]+");
  private static final Pattern REPEATED_DASHES = Pattern.compile("-{2,}");

  private Slugs() {}

  public static String of(String title) {
    if (title == null) {
      return null;
    }
    String composed = Normalizer.normalize(title, Normalizer.Form.NFC);
    StringBuilder ascii = new StringBuilder(composed.length());
    composed
        .codePoints()
        .forEach(
            cp -> {
              if (cp < 0x80) {
                ascii.appendCodePoint(cp);
              } else {
                String approximation = cp <= 0xFFFF ? ASCII.get((char) cp) : null;
                ascii.append(approximation != null ? approximation : "?");
              }
            });
    String slug = SEPARATORS.matcher(ascii).replaceAll("-");
    slug = REPEATED_DASHES.matcher(slug).replaceAll("-");
    if (slug.startsWith("-")) {
      slug = slug.substring(1);
    }
    if (slug.endsWith("-")) {
      slug = slug.substring(0, slug.length() - 1);
    }
    return slug.toLowerCase(Locale.ROOT);
  }
}
