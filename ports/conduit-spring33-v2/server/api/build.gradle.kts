plugins {
    java
    alias(libs.plugins.spring.boot)
}

// Spring Boot application: controllers, DTOs, security, error mapping, configuration.
dependencies {
    implementation(project(":module:core"))
    implementation(project(":module:persistence"))
    implementation(libs.spring.boot.starter.web)
    implementation(libs.spring.boot.starter.validation)
    implementation(libs.spring.boot.starter.security)
    implementation(libs.spring.boot.starter.oauth2.resource.server)
    implementation(libs.spring.boot.starter.data.jpa)
    runtimeOnly(libs.postgresql)
    annotationProcessor(libs.spring.boot.configuration.processor)

    testImplementation(libs.spring.boot.starter.test)
    testImplementation(libs.spring.security.test)
}

tasks.named<org.springframework.boot.gradle.tasks.bundling.BootJar>("bootJar") {
    archiveFileName.set("conduit-api.jar")
}
tasks.named<Jar>("jar") { enabled = false }
