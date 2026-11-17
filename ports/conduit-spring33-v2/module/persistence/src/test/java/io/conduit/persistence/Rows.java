package io.conduit.persistence;

import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;

/** Raw-SQL helpers: constraint tests write rows the way no service would. */
public final class Rows {

  private Rows() {}

  public static long user(JdbcTemplate jdbc, String username, String email) {
    return jdbc.queryForObject(
        "INSERT INTO users (username, email, password_digest, created_at, updated_at)"
            + " VALUES (?, ?, 'digest', now(), now()) RETURNING id",
        Long.class,
        username,
        email);
  }

  public static long article(JdbcTemplate jdbc, Long userId, String slug) {
    return jdbc.queryForObject(
        "INSERT INTO articles (title, slug, description, body, user_id, created_at, updated_at)"
            + " VALUES (?, ?, 'd', 'b', ?, now(), now()) RETURNING id",
        Long.class,
        slug,
        slug,
        userId);
  }

  public static long comment(JdbcTemplate jdbc, Long articleId, Long userId, String body) {
    return jdbc.queryForObject(
        "INSERT INTO comments (body, article_id, user_id, created_at, updated_at)"
            + " VALUES (?, ?, ?, now(), now()) RETURNING id",
        Long.class,
        body,
        articleId,
        userId);
  }

  public static long tag(JdbcTemplate jdbc, String name) {
    return jdbc.queryForObject(
        "INSERT INTO tags (name, created_at, updated_at) VALUES (?, now(), now()) RETURNING id",
        Long.class,
        name);
  }

  public static List<String> columns(JdbcTemplate jdbc, String table) {
    return jdbc.queryForList(
        "SELECT column_name FROM information_schema.columns"
            + " WHERE table_schema = current_schema() AND table_name = ? ORDER BY ordinal_position",
        String.class,
        table);
  }

  public static List<String> foreignKeys(JdbcTemplate jdbc, String table) {
    return jdbc.queryForList(
        "SELECT conname FROM pg_constraint WHERE contype = 'f' AND conrelid = ?::regclass",
        String.class,
        table);
  }
}
