package io.conduit.core.model;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

/** A tag (table {@code tags}); names are unique at the data store and may be null (RULE-012). */
@Entity
@Table(name = "tags")
public class Tag extends BaseEntity {

  @Column(name = "name")
  private String name;

  protected Tag() {}

  public Tag(String name) {
    this.name = name;
  }

  public String getName() {
    return name;
  }

  @Override
  public String toString() {
    return "Tag[id=" + getId() + ", name=" + name + "]";
  }
}
