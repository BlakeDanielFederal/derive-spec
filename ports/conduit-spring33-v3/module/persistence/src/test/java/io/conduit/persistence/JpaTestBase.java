package io.conduit.persistence;

import io.conduit.persistence.testing.PostgresTest;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * @DataJpaTest against PostgreSQL with the Flyway schema and Hibernate validate; every test rolls
 * back.
 */
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
abstract class JpaTestBase extends PostgresTest {

  @Autowired protected TestEntityManager em;
  @Autowired protected JdbcTemplate jdbc;

  protected long insertUser(String username, String email) {
    return jdbc.queryForObject(
        "insert into users (username, email, password_digest, created_at, updated_at)"
            + " values (?, ?, 'x', now(), now()) returning id",
        Long.class,
        username,
        email);
  }

  protected long insertArticle(long userId, String title) {
    return jdbc.queryForObject(
        "insert into articles (title, slug, description, body, user_id, created_at, updated_at)"
            + " values (?, ?, 'd', 'b', ?, now(), now()) returning id",
        Long.class,
        title,
        title.toLowerCase(java.util.Locale.ROOT).replace(' ', '-'),
        userId);
  }

  protected List<String> columns(String table) {
    return jdbc.queryForList(
        "select column_name from information_schema.columns where table_schema = current_schema()"
            + " and table_name = ? order by ordinal_position",
        String.class,
        table);
  }

  protected boolean nullable(String table, String column) {
    return "YES"
        .equals(
            jdbc.queryForObject(
                "select is_nullable from information_schema.columns where table_schema ="
                    + " current_schema() and table_name = ? and column_name = ?",
                String.class,
                table,
                column));
  }

  /** index name to its definition, for one table. */
  protected Map<String, String> indexes(String table) {
    return jdbc
        .queryForList(
            "select indexname, indexdef from pg_indexes where schemaname = current_schema()"
                + " and tablename = ?",
            table)
        .stream()
        .collect(
            java.util.stream.Collectors.toMap(
                r -> (String) r.get("indexname"), r -> (String) r.get("indexdef")));
  }

  protected List<String> foreignKeys(String table) {
    return jdbc.queryForList(
        "select pg_get_constraintdef(c.oid) from pg_constraint c join pg_class t on t.oid ="
            + " c.conrelid where c.contype = 'f' and t.relname = ? order by 1",
        String.class,
        table);
  }
}
