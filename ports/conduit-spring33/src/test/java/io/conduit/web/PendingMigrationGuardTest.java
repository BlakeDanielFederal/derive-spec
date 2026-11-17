package io.conduit.web;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.support.StaticListableBeanFactory;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

/** RULE-018: in development a page load fails while migrations are pending. */
class PendingMigrationGuardTest {

    private static Flyway flyway(String... locations) {
        Flyway flyway = Flyway.configure()
                .dataSource("jdbc:postgresql://localhost:5432/conduit_test", "conduit", "conduit")
                .locations(locations)
                .load();
        return flyway;
    }

    private static PendingMigrationGuard guard(Flyway flyway) {
        StaticListableBeanFactory beans = new StaticListableBeanFactory();
        beans.addBean("flyway", flyway);
        return new PendingMigrationGuard(beans.getBeanProvider(Flyway.class));
    }

    // RULE-018 Page loaded with pending migrations
    @Test
    void pendingMigrationRejectsTheRequest() {
        flyway("classpath:db/migration").migrate();
        Flyway withPending = flyway("classpath:db/migration", "classpath:db/pending-probe");
        assertThat(withPending.info().pending()).hasSize(1);

        MockFilterChain chain = new MockFilterChain();
        assertThatThrownBy(() -> guard(withPending).doFilter(new MockHttpServletRequest("GET", "/api/tags"),
                new MockHttpServletResponse(), chain))
                .isInstanceOf(PendingMigrationGuard.PendingMigrationError.class)
                .hasMessageContaining("Migrations are pending");
        assertThat(chain.getRequest()).isNull();
    }

    // RULE-018 Migrations applied
    @Test
    void appliedMigrationsServeTheRequest() throws Exception {
        Flyway migrated = flyway("classpath:db/migration");
        migrated.migrate();
        MockFilterChain chain = new MockFilterChain();
        guard(migrated).doFilter(new MockHttpServletRequest("GET", "/api/tags"), new MockHttpServletResponse(), chain);
        assertThat(chain.getRequest()).isNotNull();
    }
}
