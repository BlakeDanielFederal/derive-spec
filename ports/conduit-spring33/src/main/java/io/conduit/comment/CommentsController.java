package io.conduit.comment;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.article.Article;
import io.conduit.article.ArticleService;
import io.conduit.auth.CurrentUser;
import io.conduit.common.RecordInvalidException;
import io.conduit.common.StrongParams;
import io.conduit.user.User;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

import java.util.Map;

/**
 * Legacy CommentsController (app/controllers/comments_controller.rb) on
 * {@code resources :comments, only: [:index, :create, :destroy]} nested under
 * {@code /api/articles/:article_slug}. Every action requires a token and first looks the article
 * up with {@code find_by_slug!} (unknown slug: RecordNotFound, 404).
 *
 * <p>Legacy quirks kept (keep-by-default; design open questions unanswered):
 * <ul>
 *   <li>index renders {@code Comment.all}: every comment of every article (RULE-052);</li>
 *   <li>create permits only a top-level {@code body} ({@code params.permit(:body)}); a body
 *       nested under {@code "comment"} is ignored, so presence fails with 422 (RULE-027);</li>
 *   <li>destroy looks the id up in the current user's comments only, whatever the article in the
 *       URL; another user's or an unknown id is RecordNotFound, 404 (RULE-024);</li>
 *   <li>following is the author-follows-viewer flag of {@link CommentJson} (RULE-003).</li>
 * </ul>
 */
@RestController
public class CommentsController {

    private static final String COMMENTS = "/api/articles/{articleSlug:[^.]+}/comments";
    private static final String COMMENT = COMMENTS + "/{id:[^.]+}";

    private final ArticleService articles;
    private final CommentService comments;
    private final CommentJson json;

    public CommentsController(ArticleService articles, CommentService comments, CommentJson json) {
        this.articles = articles;
        this.comments = comments;
        this.json = json;
    }

    /** GET /api/articles/:article_slug/comments (comments#index), RULE-052. */
    @GetMapping({COMMENTS, COMMENTS + ".{format:[^.]+}"})
    public Map<String, Object> index(@PathVariable String articleSlug) {
        article(articleSlug);
        return json.all();
    }

    /** POST /api/articles/:article_slug/comments (comments#create), RULE-027: 201 with a Location. */
    @PostMapping({COMMENTS, COMMENTS + ".{format:[^.]+}"})
    public ResponseEntity<Object> create(@CurrentUser User currentUser, @PathVariable String articleSlug,
                                         @RequestBody(required = false) JsonNode body, HttpServletRequest request) {
        Article article = article(articleSlug);
        Comment saved;
        try {
            saved = comments.create(new Comment(article, currentUser, permittedBody(body, request)));
        } catch (RecordInvalidException invalid) {
            return ResponseEntity.unprocessableEntity().body(invalid.getErrors().asMap());
        }
        // location: comment -> comment_url (the top-level resources :comments route)
        return ResponseEntity.created(ServletUriComponentsBuilder.fromCurrentContextPath()
                        .path("/comments/{id}").buildAndExpand(saved.getId()).toUri())
                .body(json.of(saved.getId(), currentUser));
    }

    /** DELETE /api/articles/:article_slug/comments/:id (comments#destroy), RULE-024: 204 with no body. */
    @DeleteMapping({COMMENT, COMMENT + ".{format:[^.]+}"})
    public ResponseEntity<Object> destroy(@CurrentUser User currentUser, @PathVariable String articleSlug,
                                          @PathVariable String id) {
        article(articleSlug);
        if (!comments.destroyOwn(currentUser, id)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Couldn't find Comment with 'id'=" + id);
        }
        return ResponseEntity.noContent().build();
    }

    // ---- top-level resources :comments (RULE-065) ---------------------------------------------
    // index, create and destroy check the token, then set_article! does find_by_slug!(nil)
    // (no :article_slug on this route): RecordNotFound, 404. show and update are routed but have no
    // action (ActionNotFound, 404 before authorization), which unmapped methods give here too.

    /** GET /comments (comments#index without an article slug), RULE-065. */
    @GetMapping({"/comments", "/comments.{format:[^.]+}"})
    public Map<String, Object> topLevelIndex() {
        throw articleNotFound();
    }

    /** POST /comments (comments#create without an article slug), RULE-065. */
    @PostMapping({"/comments", "/comments.{format:[^.]+}"})
    public Map<String, Object> topLevelCreate() {
        throw articleNotFound();
    }

    /** DELETE /comments/:id (comments#destroy without an article slug), RULE-065. */
    @DeleteMapping({"/comments/{id:[^.]+}", "/comments/{id:[^.]+}.{format:[^.]+}"})
    public Map<String, Object> topLevelDestroy(@PathVariable String id) {
        throw articleNotFound();
    }

    private static ResponseStatusException articleNotFound() {
        return new ResponseStatusException(HttpStatus.NOT_FOUND, "Couldn't find Article");
    }

    /** {@code Article.find_by_slug!(params[:article_slug])}. */
    private Article article(String slug) {
        return articles.findBySlug(slug).orElseThrow(CommentsController::articleNotFound);
    }

    /**
     * {@code params.permit(:body)[:body]}. Rails merges the query string OVER the request body
     * ({@code request_parameters.merge(query_parameters)}), so a {@code body} query parameter wins;
     * otherwise the top-level {@code body} of the JSON payload. A non-scalar value is not permitted.
     */
    private static String permittedBody(JsonNode body, HttpServletRequest request) {
        String[] query = request.getParameterValues("body");
        if (query != null && query.length > 0) {
            return query[query.length - 1];
        }
        if (body != null && body.isObject() && body.has("body")) {
            JsonNode value = body.get("body");
            return StrongParams.isScalar(value) ? StrongParams.cast(value) : null;
        }
        return null;
    }
}
