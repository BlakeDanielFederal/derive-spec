package io.conduit.core.error;

/**
 * An article request carries tag input the legacy contract cannot process: a create without a tag
 * list (the article is still stored, RULE-015 open question) or an update with one (nothing
 * changes, RULE-032 open question). Legacy fails both with a server error, which the web layer
 * reproduces in one place.
 */
public class UnsupportedArticleInputException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public UnsupportedArticleInputException(String message) {
    super(message);
  }
}
