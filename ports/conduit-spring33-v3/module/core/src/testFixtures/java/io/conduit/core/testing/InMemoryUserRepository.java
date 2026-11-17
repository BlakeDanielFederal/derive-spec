package io.conduit.core.testing;

import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicLong;

/** In-memory {@link UserRepository} for unit tests. */
public class InMemoryUserRepository implements UserRepository {

  private final List<User> rows = new ArrayList<>();
  private final AtomicLong sequence = new AtomicLong();

  @Override
  public User save(User user) {
    if (user.getId() == null) {
      Ids.assign(user, sequence.incrementAndGet());
      rows.add(user);
    }
    return user;
  }

  @Override
  public Optional<User> findById(Long id) {
    return rows.stream().filter(u -> Objects.equals(u.getId(), id)).findFirst();
  }

  @Override
  public Optional<User> findByEmail(String email) {
    return rows.stream().filter(u -> Objects.equals(u.getEmail(), email)).findFirst();
  }

  @Override
  public Optional<User> findByUsername(String username) {
    return rows.stream().filter(u -> Objects.equals(u.getUsername(), username)).findFirst();
  }

  @Override
  public boolean existsByEmail(String email) {
    return findByEmail(email).isPresent();
  }

  @Override
  public boolean existsByUsername(String username) {
    return findByUsername(username).isPresent();
  }

  @Override
  public void delete(User user) {
    rows.remove(user);
  }

  /** Forgets every user and restarts the id sequence (a shared Spring test context reuses it). */
  public void clear() {
    rows.clear();
    sequence.set(0);
  }

  public List<User> all() {
    return List.copyOf(rows);
  }
}
