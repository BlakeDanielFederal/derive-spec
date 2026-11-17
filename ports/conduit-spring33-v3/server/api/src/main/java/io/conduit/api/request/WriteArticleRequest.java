package io.conduit.api.request;

import io.conduit.core.service.ArticleChanges;
import io.conduit.core.service.ArticleDraft;
import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;
import java.util.List;
import java.util.stream.Stream;

/**
 * {@code POST} and {@code PUT /api/articles}: {@code {"article": {title, description, body,
 * tagList}}}. A missing or empty article payload fails validation (400); field rules are the
 * domain's (422).
 */
public record WriteArticleRequest(@NotNull @Valid Params article) {

  public record Params(String title, String description, String body, List<String> tagList) {

    @AssertTrue(message = "the article payload is empty")
    public boolean isGiven() {
      return Stream.of(title, description, body, tagList).anyMatch(v -> v != null);
    }

    public ArticleDraft toDraft() {
      return new ArticleDraft(title, description, body, tagList);
    }

    public ArticleChanges toChanges() {
      return new ArticleChanges(title, description, body, tagList);
    }
  }
}
