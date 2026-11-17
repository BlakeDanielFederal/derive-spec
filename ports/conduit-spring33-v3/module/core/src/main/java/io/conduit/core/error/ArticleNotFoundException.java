package io.conduit.core.error;

/**
 * No article has the requested slug. Legacy has no not-found handling for slug-addressed article
 * actions and fails the request with a server error (RULE-034 open question); the web layer maps
 * this exception to that status in one place.
 */
public class ArticleNotFoundException extends RuntimeException {

  private static final long serialVersionUID = 1L;

  public ArticleNotFoundException(String slug) {
    super("No article with slug " + slug);
  }
}
