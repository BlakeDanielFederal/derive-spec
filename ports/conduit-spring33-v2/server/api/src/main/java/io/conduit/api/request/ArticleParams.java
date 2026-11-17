package io.conduit.api.request;

import com.fasterxml.jackson.annotation.JsonIgnore;
import jakarta.validation.constraints.AssertTrue;
import java.util.List;

/**
 * The article fields a client may send (create and update). Other fields are ignored. An empty
 * {@code article} object is refused like a missing one (400, as legacy); the presence and
 * uniqueness rules live in the domain service.
 */
public record ArticleParams(String title, String description, String body, List<String> tagList) {

  @JsonIgnore
  @AssertTrue(message = "must not be empty")
  public boolean isGiven() {
    return title != null || description != null || body != null || tagList != null;
  }
}
