package io.conduit.user;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface UserRepository extends JpaRepository<User, Long> {

    boolean existsByEmail(String email);

    boolean existsByUsername(String username);

    Optional<User> findByEmail(String email);

    Optional<User> findByUsername(String username);

    /** Removes the followers rows pointing at a user (legacy HABTM :followers join rows on destroy). */
    @Modifying(flushAutomatically = true)
    @Query(value = "DELETE FROM followers WHERE following_id = :id", nativeQuery = true)
    int deleteFollowerRowsOf(@Param("id") Long id);
}
