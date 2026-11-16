package io.conduit.config;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Production logging, observed on a real child process booted with the default profile
 * (RULE-076 level and request tag, RULE-078 deprecations and formatter, RULE-079 destination).
 */
class ProductionLoggingTest {

    /** Ruby Logger::Formatter: {@code I, [2026-11-16T05:44:41.829000 #123]  INFO -- : [tag] msg}. */
    static final String FORMATTED_INFO =
            "I, \\[\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\d\\.\\d{6} #\\d+]  INFO -- : \\[" + LogProbe.REQUEST_ID + "] "
                    + LogProbe.INFO_LINE;

    @TempDir
    Path workDir;

    record Run(String stdout, String stderr, String logFile) {
    }

    Run probe(Map<String, String> env) throws Exception {
        List<String> cmd = new ArrayList<>(List.of(
                Path.of(System.getProperty("java.home"), "bin", "java").toString(),
                "-cp", System.getProperty("java.class.path"), LogProbe.class.getName()));
        ProcessBuilder pb = new ProcessBuilder(cmd).directory(workDir.toFile());
        pb.environment().remove("RAILS_LOG_TO_STDOUT");
        pb.environment().remove("RAILS_ENV");
        pb.environment().remove("SPRING_PROFILES_ACTIVE");
        pb.environment().putAll(env);
        File out = workDir.resolve("stdout.txt").toFile();
        File err = workDir.resolve("stderr.txt").toFile();
        pb.redirectOutput(out).redirectError(err);
        Process p = pb.start();
        assertThat(p.waitFor(60, TimeUnit.SECONDS)).isTrue();
        assertThat(p.exitValue()).as(Files.readString(err.toPath())).isZero();
        Path logFile = workDir.resolve("log/production.log");
        return new Run(Files.readString(out.toPath()), Files.readString(err.toPath()),
                Files.exists(logFile) ? Files.readString(logFile, StandardCharsets.UTF_8) : "");
    }

    // RULE-076 Debug message suppressed
    @Test
    void debugMessageSuppressed() throws Exception {
        Run run = probe(Map.of());
        assertThat(run.logFile()).contains(LogProbe.INFO_LINE).doesNotContain(LogProbe.DEBUG_LINE);
    }

    // RULE-076 Info message tagged
    @Test
    void infoMessageTaggedWithRequestId() throws Exception {
        Run run = probe(Map.of());
        assertThat(run.logFile()).containsPattern("\\[" + LogProbe.REQUEST_ID + "] " + LogProbe.INFO_LINE);
    }

    // RULE-078 Deprecated API used
    @Test
    void deprecationNotReported() throws Exception {
        Run run = probe(Map.of());
        assertThat(run.logFile() + run.stdout() + run.stderr()).doesNotContain(LogProbe.DEPRECATION);
    }

    // RULE-078 Log line written
    @Test
    void lineUsesStandardLoggerFormatter() throws Exception {
        Run run = probe(Map.of());
        assertThat(run.logFile().lines().filter(l -> l.contains(LogProbe.INFO_LINE)))
                .singleElement().asString().matches(FORMATTED_INFO);
    }

    // RULE-079 Stdout logging enabled
    @Test
    void stdoutLoggingEnabled() throws Exception {
        Run run = probe(Map.of("RAILS_LOG_TO_STDOUT", "1"));
        assertThat(run.stdout().lines().filter(l -> l.contains(LogProbe.INFO_LINE)))
                .singleElement().asString().matches(FORMATTED_INFO);
        assertThat(run.logFile()).doesNotContain(LogProbe.INFO_LINE);
    }

    // RULE-079 Stdout logging not enabled (unset, and blank counts as unset)
    @Test
    void stdoutLoggingNotEnabled() throws Exception {
        Run unset = probe(Map.of());
        assertThat(unset.stdout()).doesNotContain(LogProbe.INFO_LINE);
        assertThat(unset.logFile()).contains(LogProbe.INFO_LINE);

        Files.deleteIfExists(workDir.resolve("log/production.log"));
        Run blank = probe(Map.of("RAILS_LOG_TO_STDOUT", "   "));
        assertThat(blank.stdout()).doesNotContain(LogProbe.INFO_LINE);
        assertThat(blank.logFile()).contains(LogProbe.INFO_LINE);
    }
}
