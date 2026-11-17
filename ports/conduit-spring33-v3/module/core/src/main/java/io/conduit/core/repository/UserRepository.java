package io.conduit.core.repository;

import io.conduit.core.model.User;
import java.util.Optional;

/** Users storage, implemented by the persistence module. */
public interface UserRepository {

  User save(User user);

  Optional<User> findById(Long id);

  Optional<User> findByEmail(String email);

  Optional<User> findByUsername(String username);

  boolean existsByEmail(String email);

  boolean existsByUsername(String username);

  void delete(User user);
}
