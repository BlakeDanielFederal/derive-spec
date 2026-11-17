package io.conduit.persistence.adapter;

import io.conduit.core.model.Tag;
import io.conduit.core.repository.TagRepository;
import io.conduit.persistence.jpa.TagJpaRepository;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Repository;

/** Implements the core {@link TagRepository} port with Spring Data JPA. */
@Repository
public class TagRepositoryAdapter implements TagRepository {

  private final TagJpaRepository jpa;

  public TagRepositoryAdapter(TagJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public List<String> findAllNames() {
    return jpa.findAllNames();
  }

  @Override
  public Optional<Tag> findByName(String name) {
    return jpa.findByName(name);
  }

  @Override
  public Tag save(Tag tag) {
    return jpa.save(tag);
  }
}
