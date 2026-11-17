package io.conduit.web;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.flywaydb.core.Flyway;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

/**
 * Development only (RULE-018, legacy {@code active_record.migration_error = :page_load}): while the
 * database has migrations that have not been applied, every request fails with a
 * {@link PendingMigrationError} (rendered as a 500 debug report) until they are run.
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 3)
@ConditionalOnProperty(name = "conduit.dev.reject-requests-with-pending-migrations", havingValue = "true")
public class PendingMigrationGuard extends OncePerRequestFilter {

    private final ObjectProvider<Flyway> flyway;

    public PendingMigrationGuard(ObjectProvider<Flyway> flyway) {
        this.flyway = flyway;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        Flyway migrations = flyway.getIfAvailable();
        if (migrations != null && migrations.info().pending().length > 0) {
            throw new PendingMigrationError();
        }
        chain.doFilter(request, response);
    }

    /** Legacy ActiveRecord::PendingMigrationError. */
    public static class PendingMigrationError extends RuntimeException {
        public PendingMigrationError() {
            super("Migrations are pending. To resolve this issue, run the pending migrations "
                    + "(legacy: bin/rails db:migrate RAILS_ENV=development)");
        }
    }
}
