package io.conduit.core.repository;

import io.conduit.core.model.User;
import java.util.Optional;

/** Port for storing and finding users; implemented by the persistence module. */
public interface UserRepository {

  User save(User user);

  Optional<User> findById(Long id);

  Optional<User> findByEmail(String email);

  Optional<User> findByUsername(String username);

  boolean existsByUsername(String username);

  boolean existsByEmail(String email);

  void delete(User user);
}
