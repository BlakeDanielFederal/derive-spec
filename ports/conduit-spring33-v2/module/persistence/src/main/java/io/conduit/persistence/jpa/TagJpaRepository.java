package io.conduit.persistence.jpa;

import io.conduit.core.model.Tag;
import org.springframework.data.jpa.repository.JpaRepository;

/** Spring Data repository for {@link Tag}. */
public interface TagJpaRepository extends JpaRepository<Tag, Long> {}
