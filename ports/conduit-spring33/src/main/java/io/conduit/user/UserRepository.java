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

    /** Legacy {@code following.include?(user)}: any followers row for the pair. */
    @Query(value = "SELECT EXISTS (SELECT 1 FROM followers WHERE follower_id = :follower AND following_id = :following)",
            nativeQuery = true)
    boolean existsFollow(@Param("follower") Long follower, @Param("following") Long following);

    /** Legacy {@code following << user}: one followers row. */
    @Modifying(flushAutomatically = true)
    @Query(value = "INSERT INTO followers (follower_id, following_id) VALUES (:follower, :following)", nativeQuery = true)
    int insertFollow(@Param("follower") Long follower, @Param("following") Long following);

    /** Legacy {@code following.delete(user)}: every followers row for the pair. */
    @Modifying(flushAutomatically = true)
    @Query(value = "DELETE FROM followers WHERE follower_id = :follower AND following_id = :following", nativeQuery = true)
    int deleteFollow(@Param("follower") Long follower, @Param("following") Long following);

    /** Removes the followers rows pointing at a user (legacy HABTM :followers join rows on destroy). */
    @Modifying(flushAutomatically = true)
    @Query(value = "DELETE FROM followers WHERE following_id = :id", nativeQuery = true)
    int deleteFollowerRowsOf(@Param("id") Long id);
}
