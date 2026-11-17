package io.conduit;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.security.servlet.UserDetailsServiceAutoConfiguration;
import org.springframework.boot.context.ApplicationPidFileWriter;

// No generated in-memory user: authentication arrives with a later change (API-only, stateless).
@SpringBootApplication(exclude = UserDetailsServiceAutoConfiguration.class)
public class ConduitApplication {

    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(ConduitApplication.class);
        // RULE-083: write the process id to spring.pid.file (PIDFILE, default tmp/pids/server.pid).
        app.addListeners(new ApplicationPidFileWriter());
        try {
            app.run(args);
        } catch (RuntimeException | Error failure) {
            if (failure.getClass().getName().endsWith("SilentExitException")) {
                throw failure; // devtools restart (development, RULE-041)
            }
            // A boot failure reaches the process's stderr like an uncaught Ruby exception, even when
            // the log itself goes to the production log file (RULE-079).
            failure.printStackTrace();
            System.exit(1);
        }
    }
}
