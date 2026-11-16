package io.conduit.article;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.auth.AuthorizationInterceptor;
import io.conduit.auth.CurrentUser;
import io.conduit.auth.Ownership;
import io.conduit.common.LegacyServerError;
import io.conduit.common.RecordInvalidException;
import io.conduit.user.User;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Legacy ArticlesController (app/controllers/articles_controller.rb), authoring actions:
 * create, show, update and destroy on {@code resources :articles, param: :slug} under /api.
 * Every action requires a token (no opt-out in legacy). Index, feed and favorite belong to
 * other changes.
 *
 * <p>Legacy quirks kept (keep-by-default; design open questions unanswered):
 * <ul>
 *   <li>create answers 200, not 201; a request without a permitted {@code tagList} saves the
 *       article and then fails with 500 ({@code sync_tags(nil)});</li>
 *   <li>an unknown slug raises (500) in show, update and destroy (RULE-013);</li>
 *   <li>a non-owner gets 401 {@code {"errors":"Unauthorized"}}, not 403 (RULE-005, RULE-023);</li>
 *   <li>update with a {@code tagList} raises UnknownAttributeError (500) and changes nothing;</li>
 *   <li>validation failures render the bare errors hash with 422.</li>
 * </ul>
 */
@RestController
public class ArticlesController {

    private static final String ARTICLE = "/api/articles/{slug:[^.]+}";
    private static final String ARTICLE_FORMAT = ARTICLE + ".{format:[^.]+}";

    private final ArticleService articles;
    private final ArticleJson json;

    public ArticlesController(ArticleService articles, ArticleJson json) {
        this.articles = articles;
        this.json = json;
    }

    /** POST /api/articles (articles#create), RULE-025. */
    @PostMapping({"/api/articles", "/api/articles.{format:[^.]+}"})
    public ResponseEntity<Object> create(@CurrentUser User currentUser, @RequestBody(required = false) JsonNode body) {
        ArticleParams params = ArticleParams.require(body);
        Article article = new Article();
        article.setUser(currentUser);
        params.applyTo(article);
        Article saved;
        try {
            saved = articles.create(article);
        } catch (RecordInvalidException invalid) {
            return ResponseEntity.unprocessableEntity().body(invalid.getErrors().asMap());
        }
        if (!params.hasTagList()) {
            // the article stays saved: legacy has no transaction around the action
            throw LegacyServerError.nilReceiver("each");
        }
        articles.syncTags(saved.getId(), params.tagList());
        return ResponseEntity.ok(json.rooted(saved.getId(), currentUser, List.of()));
    }

    /** GET /api/articles/:slug (articles#show). */
    @GetMapping({ARTICLE, ARTICLE_FORMAT})
    public Map<String, Object> show(@CurrentUser User currentUser, @PathVariable String slug) {
        Article article = articles.findBySlug(slug)
                // nil.as_json({}, user): ArgumentError
                .orElseThrow(() -> new LegacyServerError("wrong number of arguments (given 2, expected 0..1)"));
        return json.rooted(article.getId(), currentUser, List.of());
    }

    /** PUT/PATCH /api/articles/:slug (articles#update), RULE-005. */
    @RequestMapping(path = {ARTICLE, ARTICLE_FORMAT}, method = {RequestMethod.PUT, RequestMethod.PATCH})
    public ResponseEntity<Object> update(@CurrentUser User currentUser, @PathVariable String slug,
                                         @RequestBody(required = false) JsonNode body) {
        Article article = owned(slug);
        if (!Ownership.owner(article, currentUser)) {
            return unauthorized();
        }
        ArticleParams params = ArticleParams.require(body);
        if (params.hasTagList()) {
            throw new LegacyServerError("unknown attribute 'tagList' for Article.");
        }
        List<String> written = new ArrayList<>(params.applyTo(article));
        written.add("slug");
        try {
            articles.update(article);
        } catch (RecordInvalidException invalid) {
            return ResponseEntity.unprocessableEntity().body(invalid.getErrors().asMap());
        }
        return ResponseEntity.ok(json.rooted(article.getId(), currentUser, written));
    }

    /** DELETE /api/articles/:slug (articles#destroy), RULE-023: 204 with no body. */
    @DeleteMapping({ARTICLE, ARTICLE_FORMAT})
    public ResponseEntity<Object> destroy(@CurrentUser User currentUser, @PathVariable String slug) {
        Article article = owned(slug);
        if (!Ownership.owner(article, currentUser)) {
            return unauthorized();
        }
        articles.destroy(article);
        return ResponseEntity.noContent().build();
    }

    /** {@code set_article!} then {@code owner?(@article)}: a nil article raises (500). */
    private Article owned(String slug) {
        return articles.findBySlug(slug).orElseThrow(() -> LegacyServerError.nilReceiver("user_id"));
    }

    private static ResponseEntity<Object> unauthorized() {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(AuthorizationInterceptor.Unauthorized.body("errors"));
    }
}
