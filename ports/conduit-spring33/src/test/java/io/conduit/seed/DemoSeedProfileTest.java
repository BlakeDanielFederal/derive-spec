package io.conduit.seed;

import io.conduit.support.PostgresIntegrationTest;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-045: the demo seed is wired for the dev and test profiles, never under production. */
class DemoSeedProfileTest {

    @Nested
    @SpringBootTest
    @ActiveProfiles({"test", "production"})
    class UnderProductionProfile {

        @Autowired
        ApplicationContext context;

        @Autowired
        JdbcTemplate jdbc;

        @Test
        void seedDoesNotRunUnderTheProductionProfile() {
            assertThat(context.getBeansOfType(DemoUsersSeed.class)).isEmpty();
            assertThat(context.getBeansOfType(DemoSeedRunner.class)).isEmpty();
            assertThat(jdbc.queryForObject("SELECT count(*) FROM users WHERE email = 'john@email.com'", Long.class)).isZero();
        }
    }

    @Nested
    class UnderTestProfile extends PostgresIntegrationTest {

        @Autowired
        ApplicationContext context;

        @Test
        void seedRunnerIsActiveUnderTheTestProfile() {
            assertThat(context.getBeansOfType(DemoSeedRunner.class)).hasSize(1);
        }
    }
}
