package io.conduit.api.response;

import java.util.List;

/** {@code {"tags": [names]}}. */
public record TagsResponse(List<String> tags) {}
