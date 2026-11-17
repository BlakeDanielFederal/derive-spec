package io.conduit.persistence;

import io.conduit.persistence.config.PersistenceConfig;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

/** Boot configuration for the persistence slice tests (the module has no application class). */
@SpringBootConfiguration
@EnableAutoConfiguration
@Import(PersistenceConfig.class)
public class PersistenceTestApplication {}
