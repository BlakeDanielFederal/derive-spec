package io.conduit.core.service;

import io.conduit.core.repository.FollowRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

/** In-memory fake of the follow repository port: one entry per followers row. */
class InMemoryFollowRepository implements FollowRepository {

  record Row(Long followerId, Long followingId) {}

  final List<Row> rows = new ArrayList<>();

  @Override
  public boolean exists(Long followerId, Long followingId) {
    return rows.stream()
        .anyMatch(
            r ->
                Objects.equals(r.followerId(), followerId)
                    && Objects.equals(r.followingId(), followingId));
  }

  @Override
  public void add(Long followerId, Long followingId) {
    rows.add(new Row(followerId, followingId));
  }

  @Override
  public void remove(Long followerId, Long followingId) {
    rows.removeIf(
        r ->
            Objects.equals(r.followerId(), followerId)
                && Objects.equals(r.followingId(), followingId));
  }
}
