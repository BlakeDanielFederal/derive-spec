package io.conduit.seed;

import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

/** Runs the demo seed at startup under the dev and test profiles only (design D10). */
@Component
@Profile(DemoUsersSeed.PROFILES)
public class DemoSeedRunner implements ApplicationRunner {

    private final DemoUsersSeed seed;

    public DemoSeedRunner(DemoUsersSeed seed) {
        this.seed = seed;
    }

    @Override
    public void run(ApplicationArguments args) {
        seed.run();
    }
}
