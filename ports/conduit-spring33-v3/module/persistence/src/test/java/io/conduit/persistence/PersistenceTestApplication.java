package io.conduit.persistence;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Import;

/** Boot configuration for the persistence module's own @DataJpaTest slices. */
@SpringBootApplication
@Import(PersistenceConfiguration.class)
public class PersistenceTestApplication {}
