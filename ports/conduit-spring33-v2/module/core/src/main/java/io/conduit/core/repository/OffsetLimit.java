package io.conduit.core.repository;

/**
 * One page of a list by offset and limit: skip {@code offset} items, return at most {@code limit}.
 */
public record OffsetLimit(int offset, int limit) {

  public OffsetLimit {
    if (offset < 0 || limit < 0) {
      throw new IllegalArgumentException("offset and limit must not be negative");
    }
  }
}
