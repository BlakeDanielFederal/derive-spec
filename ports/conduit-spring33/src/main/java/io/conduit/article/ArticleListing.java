package io.conduit.article;

import io.conduit.user.User;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.util.ArrayList;
import java.util.List;

/**
 * The legacy article listing and feed queries (app/controllers/articles_controller.rb:4-19 with
 * the scopes of app/models/article.rb:12-14), reproduced as the SQL ActiveRecord generates:
 *
 * <ul>
 *   <li>{@code Article.order(created_at: :desc).includes(:user)}; ties fall back to id order
 *       (SQLite's sort keeps the rowid scan order).</li>
 *   <li>tag: {@code joins(:tags).where('tags.name = ?')}; author: {@code joins(:user)
 *       .where('users.username = ?')}; favorited: {@code joins(:users).where('users.username = ?')}.
 *       Matching is exact.</li>
 *   <li>The joins are inner joins, so an article linked to the same tag twice is listed twice,
 *       except with the author filter: {@code joins(:user)} plus {@code includes(:user)} makes
 *       ActiveRecord eager-load, which lists each article once (and pages distinct ids).</li>
 *   <li>With both author and favorited, ActiveRecord joins the author as {@code users} and the
 *       favoriters as {@code users_articles}; both string conditions name {@code users}, so the
 *       favorited value is compared with the author's username and the favoriters join only
 *       requires at least one favoriter. Kept as legacy.</li>
 *   <li>Offset and limit apply to the composed query, after the filters.</li>
 * </ul>
 */
@Component
public class ArticleListing {

    /** Offset/limit as the legacy controller passes them, already cast; null limit = no limit. */
    public record Page(long offset, Long limit) {
    }

    private final NamedParameterJdbcTemplate jdbc;

    public ArticleListing(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** {@code ArticlesController#index}: the article ids in listing order, duplicates included. */
    @Transactional(readOnly = true)
    public List<Long> index(String tag, String author, String favorited, Page page) {
        StringBuilder from = new StringBuilder(" FROM articles a");
        List<String> where = new ArrayList<>();
        MapSqlParameterSource params = new MapSqlParameterSource();
        if (author != null) {
            from.append(" JOIN users au ON au.id = a.user_id");
        }
        if (tag != null) {
            from.append(" JOIN articles_tags atg ON atg.article_id = a.id JOIN tags t ON t.id = atg.tag_id");
            where.add("t.name = :tag");
            params.addValue("tag", tag);
        }
        if (author != null) {
            where.add("au.username = :author");
            params.addValue("author", author);
        }
        if (favorited != null) {
            from.append(" JOIN articles_users fav ON fav.article_id = a.id JOIN users uf ON uf.id = fav.user_id");
            where.add((author != null ? "au" : "uf") + ".username = :favorited");
            params.addValue("favorited", favorited);
        }
        String condition = where.isEmpty() ? "" : " WHERE " + String.join(" AND ", where);
        String select = author != null
                ? "SELECT id FROM (SELECT DISTINCT a.id, a.created_at" + from + condition + ") d"
                + " ORDER BY created_at DESC, id ASC"
                : "SELECT a.id" + from + condition + " ORDER BY a.created_at DESC, a.id ASC";
        return jdbc.queryForList(select + paging(page, params), params, Long.class);
    }

    /** {@code ArticlesController#feed}: ids of the articles whose author is in {@code current_user.followers}. */
    @Transactional(readOnly = true)
    public List<Long> feed(User currentUser) {
        return jdbc.queryForList("SELECT a.id FROM articles a WHERE a.user_id IN "
                        + "(SELECT f.follower_id FROM followers f WHERE f.following_id = :me)"
                        + " ORDER BY a.created_at DESC, a.id ASC",
                new MapSqlParameterSource("me", currentUser.getId()), Long.class);
    }

    /** SQLite semantics: a negative LIMIT is no limit, a negative OFFSET is none. */
    private static String paging(Page page, MapSqlParameterSource params) {
        if (page == null) {
            return "";
        }
        StringBuilder sql = new StringBuilder();
        if (page.limit() != null && page.limit() >= 0) {
            sql.append(" LIMIT :limit");
            params.addValue("limit", page.limit());
        }
        sql.append(" OFFSET :offset");
        params.addValue("offset", Math.max(0, page.offset()));
        return sql.toString();
    }
}
