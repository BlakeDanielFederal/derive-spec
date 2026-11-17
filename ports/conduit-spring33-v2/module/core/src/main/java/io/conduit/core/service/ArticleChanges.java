package io.conduit.core.service;

/**
 * Changes to an article. A null field is left unchanged. {@code tagListGiven} is true when the
 * request carried a tag list, which an update cannot apply (legacy contract, see {@link
 * io.conduit.core.error.UnsupportedArticleInputException}).
 */
public record ArticleChanges(String title, String description, String body, boolean tagListGiven) {

  public ArticleChanges(String title, String description, String body) {
    this(title, description, body, false);
  }
}
