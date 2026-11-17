plugins {
    java
    alias(libs.plugins.spring.boot) apply false
    alias(libs.plugins.spotless) apply false
}

val catalog = libs

subprojects {
    // Container projects (module, server) only group the real modules.
    if (childProjects.isNotEmpty()) return@subprojects

    apply(plugin = "java")
    apply(plugin = "com.diffplug.spotless")

    group = "io.conduit"
    version = "0.1.0"

    extensions.configure<JavaPluginExtension> {
        toolchain { languageVersion.set(JavaLanguageVersion.of(21)) }
    }

    repositories { mavenCentral() }

    dependencies {
        // One BOM for every module: Spring Boot's managed versions.
        "implementation"(platform(catalog.spring.boot.dependencies))
        "testImplementation"(platform(catalog.spring.boot.dependencies))
        "testImplementation"(platform(catalog.testcontainers.bom))
        "annotationProcessor"(platform(catalog.spring.boot.dependencies))
        "testImplementation"(catalog.junit.jupiter)
        "testImplementation"(catalog.assertj.core)
        "testRuntimeOnly"(catalog.junit.platform.launcher)
    }

    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
        options.release.set(21)
        // Lint: all javac warnings except the noisy ones, as errors.
        options.compilerArgs.addAll(listOf("-Xlint:all,-processing,-serial", "-Werror", "-parameters"))
    }

    tasks.withType<Test>().configureEach {
        useJUnitPlatform()
        systemProperty("user.timezone", "UTC")
        testLogging { events("failed"); exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL }
    }

    extensions.configure<com.diffplug.gradle.spotless.SpotlessExtension> {
        java {
            target("src/**/*.java")
            googleJavaFormat(catalog.versions.google.java.format.get())
            removeUnusedImports()
            trimTrailingWhitespace()
            endWithNewline()
        }
    }
}
