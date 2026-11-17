package io.conduit.core.error;

/**
 * What a route addresses does not exist, on a route where legacy answers 404 for that: the article
 * slug of a comment action (RULE-008) and a comment id outside the current user's comments
 * (RULE-028). (Article and profile routes answer an unknown slug or username with 500 instead; see
 * {@link ArticleNotFoundException}.)
 */
public class NotFoundException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public NotFoundException(String message) {
    super(message);
  }
}
