package io.conduit.core.testing;

import io.conduit.core.model.Follow;
import io.conduit.core.repository.FollowRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

/** In-memory {@link FollowRepository} for unit tests; like the store, it allows any pair. */
public class InMemoryFollowRepository implements FollowRepository {

  private final List<Follow> rows = new ArrayList<>();
  private final AtomicLong sequence = new AtomicLong();

  @Override
  public Follow save(Follow follow) {
    if (follow.getId() == null) {
      Ids.assign(follow, Follow.class, sequence.incrementAndGet());
      rows.add(follow);
    }
    return follow;
  }

  @Override
  public boolean exists(Long followerId, Long followingId) {
    return rows.stream().anyMatch(f -> pair(f, followerId, followingId));
  }

  @Override
  public void deleteAll(Long followerId, Long followingId) {
    rows.removeIf(f -> pair(f, followerId, followingId));
  }

  @Override
  public void deleteAllInvolving(Long userId) {
    rows.removeIf(
        f ->
            Objects.equals(f.getFollowerId(), userId)
                || Objects.equals(f.getFollowingId(), userId));
  }

  public List<Follow> all() {
    return List.copyOf(rows);
  }

  public void clear() {
    rows.clear();
    sequence.set(0);
  }

  private static boolean pair(Follow f, Long followerId, Long followingId) {
    return Objects.equals(f.getFollowerId(), followerId)
        && Objects.equals(f.getFollowingId(), followingId);
  }
}
