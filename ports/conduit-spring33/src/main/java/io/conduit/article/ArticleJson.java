package io.conduit.article;

import io.conduit.common.RailsTime;
import io.conduit.user.User;
import io.conduit.user.UserJson;
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;

/**
 * The one representation of an article (legacy {@code Article#as_json(options, current_user)}):
 * the article's own columns except id and user_id, then {@code author} (the author's public
 * user JSON), {@code favorited} (whether the viewer is among the article's favouriters; false
 * for no viewer), {@code favoritesCount} (articles_users rows) and {@code tagList} (one name per
 * articles_tags row, duplicates included).
 *
 * <p>Column order: an article read from the database lists its columns in schema order (title,
 * slug, description, body, created_at, updated_at). An article that was just updated lists the
 * attributes written during the request first, in write order (Rails materializes written
 * attributes first), then the rest in schema order; pass them as {@code writtenFirst}.
 */
@Component
public class ArticleJson {

    private static final List<String> COLUMNS = List.of("title", "slug", "description", "body", "created_at", "updated_at");
    private static final Map<String, Function<Article, Object>> READERS = Map.of(
            "title", Article::getTitle,
            "slug", Article::getSlug,
            "description", Article::getDescription,
            "body", Article::getBody,
            "created_at", a -> RailsTime.json(a.getCreatedAt()),
            "updated_at", a -> RailsTime.json(a.getUpdatedAt()));

    private final ArticleRepository articles;
    private final EntityManager entityManager;

    public ArticleJson(ArticleRepository articles, EntityManager entityManager) {
        this.articles = articles;
        this.entityManager = entityManager;
    }

    /** {@code {"article": article.as_json({}, viewer)}} for the stored article {@code id}. */
    @Transactional(readOnly = true)
    public Map<String, Object> rooted(Long id, User viewer, List<String> writtenFirst) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("article", of(articles.findById(id).orElseThrow(), viewer, writtenFirst));
        return out;
    }

    /**
     * Legacy {@code render json: { articles: @articles, articlesCount: @articles.count }} for the
     * article ids in listing order (duplicates included). Each element is serialized by the JSON
     * encoder as {@code article.as_json(options)}, so with no viewer: favorited is always false.
     * {@code @articles.count} counts the same (paged, de-duplicated when eager-loaded) relation,
     * which is always the number of listed elements.
     */
    @Transactional(readOnly = true)
    public Map<String, Object> listed(List<Long> ids) {
        List<Map<String, Object>> rendered = new ArrayList<>();
        for (Long id : ids) {
            rendered.add(of(articles.findById(id).orElseThrow(), null));
        }
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("articles", rendered);
        out.put("articlesCount", rendered.size());
        return out;
    }

    /** {@code article.as_json({}, viewer)}; a detached article is re-read first. */
    @Transactional(readOnly = true)
    public Map<String, Object> of(Article article, User viewer) {
        return of(article, viewer, List.of());
    }

    @Transactional(readOnly = true)
    public Map<String, Object> of(Article article, User viewer, List<String> writtenFirst) {
        Article managed = entityManager.contains(article) ? article : articles.findById(article.getId()).orElseThrow();
        Map<String, Object> out = new LinkedHashMap<>();
        for (String column : writtenFirst) {
            if (READERS.containsKey(column)) {
                out.put(column, READERS.get(column).apply(managed));
            }
        }
        for (String column : COLUMNS) {
            if (!out.containsKey(column)) {
                out.put(column, READERS.get(column).apply(managed));
            }
        }
        out.put("author", UserJson.of(managed.getUser()));
        out.put("favorited", viewer != null && viewer.getId() != null
                && articles.isFavoritedBy(managed.getId(), viewer.getId()));
        out.put("favoritesCount", articles.countFavorites(managed.getId()));
        out.put("tagList", articles.tagNames(managed.getId()));
        return out;
    }
}
