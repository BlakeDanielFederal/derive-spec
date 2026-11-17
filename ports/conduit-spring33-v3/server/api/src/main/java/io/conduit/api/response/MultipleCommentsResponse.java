package io.conduit.api.response;

import io.conduit.core.service.CommentDetails;
import java.util.List;

/** {@code {"comments": [comment, ...]}} (RULE-035). */
public record MultipleCommentsResponse(List<CommentView> comments) {

  public static MultipleCommentsResponse of(List<CommentDetails> details) {
    return new MultipleCommentsResponse(details.stream().map(CommentView::of).toList());
  }
}
