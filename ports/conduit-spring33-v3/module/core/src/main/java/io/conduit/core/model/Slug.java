package io.conduit.core.model;

import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Pattern;

/** Derives an article slug from its title (RULE-002). */
public final class Slug {

  private static final Pattern MARKS = Pattern.compile("\\p{M}+");
  private static final Pattern NOT_SLUG = Pattern.compile("[^A-Za-z0-9_-]+");
  private static final Pattern REPEATED_HYPHENS = Pattern.compile("-{2,}");
  private static final Pattern EDGE_HYPHENS = Pattern.compile("^-|-$");

  private Slug() {}

  /**
   * Lowercase, accents folded to ASCII, every run of other characters replaced by one hyphen, no
   * leading or trailing hyphen. "How To Train Your Dragon" gives "how-to-train-your-dragon".
   */
  public static String of(String title) {
    if (title == null) {
      return null;
    }
    String ascii = MARKS.matcher(Normalizer.normalize(title, Normalizer.Form.NFKD)).replaceAll("");
    String slug = NOT_SLUG.matcher(ascii).replaceAll("-");
    slug = REPEATED_HYPHENS.matcher(slug).replaceAll("-");
    slug = EDGE_HYPHENS.matcher(slug).replaceAll("");
    return slug.toLowerCase(Locale.ROOT);
  }
}
