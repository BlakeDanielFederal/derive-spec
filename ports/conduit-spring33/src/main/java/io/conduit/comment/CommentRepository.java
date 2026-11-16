package io.conduit.comment;

import io.conduit.user.User;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface CommentRepository extends JpaRepository<Comment, Long> {

    /** Legacy {@code user.comments}, in id order. */
    List<Comment> findByUserOrderByIdAsc(User user);

    /** Legacy {@code Comment.all} (SQLite answers in rowid order). */
    List<Comment> findAllByOrderByIdAsc();

    /** Legacy {@code user.comments.find(id)}. */
    Optional<Comment> findByIdAndUser(Long id, User user);
}
