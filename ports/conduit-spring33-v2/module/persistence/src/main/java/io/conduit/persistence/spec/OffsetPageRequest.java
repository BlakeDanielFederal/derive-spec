package io.conduit.persistence.spec;

import java.util.Objects;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

/**
 * A {@link Pageable} addressed by offset and limit rather than page number: the legacy list pages
 * by any offset, not only by multiples of the page size.
 */
public final class OffsetPageRequest implements Pageable {

  private final long offset;
  private final int limit;
  private final Sort sort;

  public OffsetPageRequest(long offset, int limit, Sort sort) {
    if (offset < 0 || limit < 1) {
      throw new IllegalArgumentException("offset must be >= 0 and limit >= 1");
    }
    this.offset = offset;
    this.limit = limit;
    this.sort = sort;
  }

  @Override
  public int getPageNumber() {
    return (int) (offset / limit);
  }

  @Override
  public int getPageSize() {
    return limit;
  }

  @Override
  public long getOffset() {
    return offset;
  }

  @Override
  public Sort getSort() {
    return sort;
  }

  @Override
  public Pageable next() {
    return new OffsetPageRequest(offset + limit, limit, sort);
  }

  @Override
  public Pageable previousOrFirst() {
    return hasPrevious()
        ? new OffsetPageRequest(Math.max(0, offset - limit), limit, sort)
        : first();
  }

  @Override
  public Pageable first() {
    return new OffsetPageRequest(0, limit, sort);
  }

  @Override
  public Pageable withPage(int pageNumber) {
    return new OffsetPageRequest((long) pageNumber * limit, limit, sort);
  }

  @Override
  public boolean hasPrevious() {
    return offset > 0;
  }

  @Override
  public boolean equals(Object o) {
    return o instanceof OffsetPageRequest other
        && offset == other.offset
        && limit == other.limit
        && sort.equals(other.sort);
  }

  @Override
  public int hashCode() {
    return Objects.hash(offset, limit, sort);
  }
}
