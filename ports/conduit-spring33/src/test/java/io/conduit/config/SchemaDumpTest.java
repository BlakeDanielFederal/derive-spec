package io.conduit.config;

import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Stream;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * RULE-061: running migrations does not regenerate any schema file. The port's schema lives only
 * in the checked-in Flyway migrations; applying them writes nothing back to the project.
 */
class SchemaDumpTest {

    // RULE-061 Migration runs in production
    @Test
    void migrationDoesNotRegenerateSchemaFile() throws Exception {
        Map<String, String> before = snapshot();
        Flyway flyway = Flyway.configure()
                .dataSource("jdbc:postgresql://localhost:5432/conduit_test", "conduit", "conduit")
                .locations("classpath:db/migration")
                .cleanDisabled(false)
                .load();
        flyway.clean();
        assertThat(flyway.migrate().migrationsExecuted).isPositive();
        assertThat(snapshot()).isEqualTo(before);
        try (Stream<Path> files = Files.walk(Path.of("src"))) {
            assertThat(files.map(p -> p.getFileName().toString()))
                    .noneMatch(n -> n.equals("schema.rb") || n.equals("structure.sql") || n.equals("schema.sql"));
        }
    }

    /** Checksums of every file under src/main/resources (where a dumped schema would land). */
    private static Map<String, String> snapshot() throws IOException {
        Map<String, String> sums = new TreeMap<>();
        try (Stream<Path> files = Files.walk(Path.of("src/main/resources"))) {
            for (Path p : files.filter(Files::isRegularFile).toList()) {
                sums.put(p.toString(), sha(p));
            }
        }
        return sums;
    }

    private static String sha(Path p) throws IOException {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(p)));
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
