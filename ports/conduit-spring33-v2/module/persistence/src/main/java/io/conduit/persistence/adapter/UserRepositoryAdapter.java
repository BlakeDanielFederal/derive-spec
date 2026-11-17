package io.conduit.persistence.adapter;

import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import java.util.Optional;
import org.springframework.stereotype.Repository;

/** Implements the core {@link UserRepository} port with Spring Data JPA. */
@Repository
public class UserRepositoryAdapter implements UserRepository {

  private final UserJpaRepository jpa;

  public UserRepositoryAdapter(UserJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public User save(User user) {
    return jpa.save(user);
  }

  @Override
  public Optional<User> findById(Long id) {
    return jpa.findById(id);
  }

  @Override
  public Optional<User> findByEmail(String email) {
    return jpa.findByEmail(email);
  }

  @Override
  public Optional<User> findByUsername(String username) {
    return jpa.findByUsername(username);
  }

  @Override
  public boolean existsByUsername(String username) {
    return jpa.existsByUsername(username);
  }

  @Override
  public boolean existsByEmail(String email) {
    return jpa.existsByEmail(email);
  }

  @Override
  public void delete(User user) {
    jpa.delete(user);
    jpa.flush();
  }
}
