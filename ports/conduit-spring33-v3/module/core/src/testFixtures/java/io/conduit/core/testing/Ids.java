package io.conduit.core.testing;

import io.conduit.core.model.BaseEntity;
import java.lang.reflect.Field;

/** Assigns database-style ids to entities held by the in-memory repositories. */
final class Ids {

  private Ids() {}

  static void assign(Object entity, Class<?> declaring, long id) {
    try {
      Field field = declaring.getDeclaredField("id");
      field.setAccessible(true);
      if (field.get(entity) == null) {
        field.set(entity, id);
      }
    } catch (ReflectiveOperationException e) {
      throw new IllegalStateException(e);
    }
  }

  static void assign(BaseEntity entity, long id) {
    assign(entity, BaseEntity.class, id);
  }
}
