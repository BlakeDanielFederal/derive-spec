package io.conduit.support;

import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/**
 * Base class for tests against the local PostgreSQL 16 test database (conduit_test).
 * Every test starts from empty tables.
 */
@SpringBootTest
@ActiveProfiles("test")
public abstract class PostgresIntegrationTest {

    @Autowired
    protected JdbcTemplate jdbc;

    @BeforeEach
    void truncateAllTables() {
        jdbc.execute("TRUNCATE users, articles, comments, tags, followers, articles_tags, articles_users "
                + "RESTART IDENTITY CASCADE");
    }

    protected long count(String table) {
        Long n = jdbc.queryForObject("SELECT count(*) FROM " + table, Long.class);
        return n == null ? 0 : n;
    }
}
