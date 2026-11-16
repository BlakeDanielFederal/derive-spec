package io.conduit.comment;

import io.conduit.user.User;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface CommentRepository extends JpaRepository<Comment, Long> {

    /** Legacy {@code user.comments}, in id order. */
    List<Comment> findByUserOrderByIdAsc(User user);
}
