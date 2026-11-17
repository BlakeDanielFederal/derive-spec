package io.conduit.comment;

import io.conduit.common.RailsTime;
import io.conduit.user.User;
import io.conduit.user.UserJson;
import io.conduit.user.UserRepository;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The one representation of a comment (legacy {@code Comment#as_json(options, current_user)},
 * RULE-003): the comment's columns except id and user_id (body, article_id, created_at,
 * updated_at, in schema order), then {@code author} (the author's public user JSON) and
 * {@code following}: whether the comment author's following list includes the viewer, i.e. the
 * AUTHOR follows the VIEWER (design open question; kept as legacy), false with no viewer.
 */
@Component
public class CommentJson {

    private final CommentRepository comments;
    private final UserRepository users;

    public CommentJson(CommentRepository comments, UserRepository users) {
        this.comments = comments;
        this.users = users;
    }

    /** {@code comment.as_json({}, viewer)} for the stored comment {@code id}. */
    @Transactional(readOnly = true)
    public Map<String, Object> of(Long id, User viewer) {
        Comment comment = comments.findById(id).orElseThrow();
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("body", comment.getBody());
        out.put("article_id", comment.getArticle().getId());
        out.put("created_at", RailsTime.json(comment.getCreatedAt()));
        out.put("updated_at", RailsTime.json(comment.getUpdatedAt()));
        out.put("author", UserJson.of(comment.getUser()));
        out.put("following", viewer != null && viewer.getId() != null
                && users.existsFollow(comment.getUser().getId(), viewer.getId()));
        return out;
    }

    /** Legacy {@code render json: { comments: Comment.all }}: every comment, in id order, with no viewer. */
    @Transactional(readOnly = true)
    public Map<String, Object> all() {
        List<Map<String, Object>> rendered = new ArrayList<>();
        for (Comment comment : comments.findAllByOrderByIdAsc()) {
            rendered.add(of(comment.getId(), null));
        }
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("comments", rendered);
        return out;
    }
}
