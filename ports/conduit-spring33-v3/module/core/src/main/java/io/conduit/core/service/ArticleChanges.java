package io.conduit.core.service;

import java.util.List;

/**
 * An article update; a null field is left unchanged. A tag list cannot be applied on update: legacy
 * fails such a request (RULE-032 open question), so a non-null {@code tagList} is rejected.
 */
public record ArticleChanges(String title, String description, String body, List<String> tagList) {

  public ArticleChanges(String title, String description, String body) {
    this(title, description, body, null);
  }
}
