package io.conduit.core.error;

/**
 * Article input the legacy contract answers with a server error rather than a validation error: a
 * create without {@code tagList}, or an update that carries one. Both are open questions in the
 * article-authoring design; until they are answered the port keeps the legacy status (500).
 */
public class UnsupportedArticleInputException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public UnsupportedArticleInputException(String message) {
    super(message);
  }
}
