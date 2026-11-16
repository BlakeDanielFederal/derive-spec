package io.conduit.article;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.auth.AuthorizationInterceptor;
import io.conduit.auth.CurrentUser;
import io.conduit.auth.Ownership;
import io.conduit.common.LegacyServerError;
import io.conduit.common.RecordInvalidException;
import io.conduit.common.RubyInteger;
import io.conduit.user.User;
import jakarta.servlet.http.HttpServletRequest;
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
 * index, feed, create, show, update and destroy on {@code resources :articles, param: :slug}
 * under /api, plus favorite/unfavorite on {@code /api/articles/:slug/favorite}. Every action
 * requires a token (no opt-out in legacy), so even the anonymous listing answers 401.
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

    /** Top-level {@code resources :articles} (config/routes.rb:4), RULE-065: member routes use :id. */
    private static final String TOP_ARTICLE = "/articles/{id:[^.]+}";
    private static final String TOP_ARTICLE_FORMAT = TOP_ARTICLE + ".{format:[^.]+}";

    private final ArticleService articles;
    private final ArticleJson json;
    private final ArticleListing listing;

    public ArticlesController(ArticleService articles, ArticleJson json, ArticleListing listing) {
        this.articles = articles;
        this.json = json;
        this.listing = listing;
    }

    /**
     * GET /api/articles (articles#index), RULE-051/RULE-055. Offset and limit apply only when both
     * are present ({@code present?}: not blank). The offset is cast like {@code String#to_i}; the
     * limit goes through {@code Kernel#Integer}, so a non-integer limit raises (500). A filter is
     * applied when its value is present.
     */
    @GetMapping({"/api/articles", "/api/articles.{format:[^.]+}", "/articles", "/articles.{format:[^.]+}"})
    public Map<String, Object> index(HttpServletRequest request) {
        String offset = lastValue(request, "offset");
        String limit = lastValue(request, "limit");
        boolean limitIsArray = limit == null && request.getParameterMap().containsKey("limit[]");
        ArticleListing.Page page = null;
        if (present(offset) && (present(limit) || limitIsArray)) {
            if (limitIsArray) {
                throw new LegacyServerError("can't convert Array into Integer");
            }
            long cast = RubyInteger.toI(offset)
                    .orElseThrow(() -> new LegacyServerError(offset + " is out of range for ActiveModel::Type::Integer"));
            Long max = RubyInteger.strict(limit)
                    .orElseThrow(() -> new LegacyServerError("invalid value for Integer(): \"" + limit + "\""));
            page = new ArticleListing.Page(cast, max);
        }
        return json.listed(listing.index(filter(request, "tag"), filter(request, "author"),
                filter(request, "favorited"), page));
    }

    /** GET /api/articles/feed (articles#feed), RULE-050: articles of the current user's followers, unpaged. */
    @GetMapping({"/api/articles/feed", "/api/articles/feed.{format:[^.]+}"})
    public Map<String, Object> feed(@CurrentUser User currentUser) {
        return json.listed(listing.feed(currentUser));
    }

    /** POST /api/articles/:slug/favorite (articles#favorite), RULE-026/RULE-031/RULE-036. */
    @PostMapping({ARTICLE + "/favorite", ARTICLE + "/favorite.{format:[^.]+}"})
    public Map<String, Object> favorite(@CurrentUser User currentUser, @PathVariable String slug) {
        Article article = articles.findBySlug(slug).orElseThrow(() -> LegacyServerError.nilReceiver("favorite"));
        articles.favorite(article, currentUser);
        return json.rooted(article.getId(), currentUser, List.of());
    }

    /** DELETE /api/articles/:slug/favorite (articles#unfavorite), RULE-026/RULE-032/RULE-036. */
    @DeleteMapping({ARTICLE + "/favorite", ARTICLE + "/favorite.{format:[^.]+}"})
    public Map<String, Object> unfavorite(@CurrentUser User currentUser, @PathVariable String slug) {
        Article article = articles.findBySlug(slug).orElseThrow(() -> LegacyServerError.nilReceiver("unfavorite"));
        articles.unfavorite(article, currentUser);
        return json.rooted(article.getId(), currentUser, List.of());
    }

    /** POST /api/articles (articles#create), RULE-025. */
    @PostMapping({"/api/articles", "/api/articles.{format:[^.]+}", "/articles", "/articles.{format:[^.]+}"})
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

    // ---- top-level resources :articles (RULE-065) ---------------------------------------------
    // The same controller serves /articles/:id, but set_article! reads params[:slug], which this
    // route never sets: find_by_slug(nil) finds nothing and show/update/destroy raise (500) once
    // the token has been checked. There is no feed or favorite route outside /api, so
    // /articles/feed is show.

    /** GET /articles/:id (articles#show with a nil slug), RULE-065. */
    @GetMapping({TOP_ARTICLE, TOP_ARTICLE_FORMAT})
    public Map<String, Object> showById(@CurrentUser User currentUser, @PathVariable String id) {
        return show(currentUser, null);
    }

    /** PUT/PATCH /articles/:id (articles#update with a nil slug), RULE-065. */
    @RequestMapping(path = {TOP_ARTICLE, TOP_ARTICLE_FORMAT}, method = {RequestMethod.PUT, RequestMethod.PATCH})
    public ResponseEntity<Object> updateById(@CurrentUser User currentUser, @PathVariable String id,
                                             @RequestBody(required = false) JsonNode body) {
        return update(currentUser, null, body);
    }

    /** DELETE /articles/:id (articles#destroy with a nil slug), RULE-065. */
    @DeleteMapping({TOP_ARTICLE, TOP_ARTICLE_FORMAT})
    public ResponseEntity<Object> destroyById(@CurrentUser User currentUser, @PathVariable String id) {
        return destroy(currentUser, null);
    }

    /** Rails {@code params[name]}: the last value of a repeated query parameter. */
    private static String lastValue(HttpServletRequest request, String name) {
        String[] values = request.getParameterValues(name);
        return values == null || values.length == 0 ? null : values[values.length - 1];
    }

    /** {@code params[name] if params[name].present?}. */
    private static String filter(HttpServletRequest request, String name) {
        String value = lastValue(request, name);
        return present(value) ? value : null;
    }

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    /** {@code set_article!} then {@code owner?(@article)}: a nil article raises (500). */
    private Article owned(String slug) {
        return articles.findBySlug(slug).orElseThrow(() -> LegacyServerError.nilReceiver("user_id"));
    }

    private static ResponseEntity<Object> unauthorized() {
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(AuthorizationInterceptor.Unauthorized.body("errors"));
    }
}
