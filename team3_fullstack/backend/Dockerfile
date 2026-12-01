# syntax=docker/dockerfile:1
# Java Backend (VLRA-84). Build context: team3_fullstack/backend.
# Tests are not run here: CI (.github/workflows/verify.yml) runs `mvnw test` separately.

FROM eclipse-temurin:25-jdk AS build
WORKDIR /src
COPY .mvn .mvn
COPY mvnw pom.xml ./
COPY src src
RUN --mount=type=cache,target=/root/.m2 \
    sh ./mvnw -B -ntp package -DskipTests \
    && cp target/backend-*.jar /tmp/app.jar

FROM eclipse-temurin:25-jre
WORKDIR /app
RUN useradd --system --create-home backend
COPY --from=build /tmp/app.jar /app/app.jar
USER backend
ENV SPRING_PROFILES_ACTIVE=rag
EXPOSE 8080
# The JRE image has no curl/wget: probe /api/v1/health with bash and /dev/tcp.
HEALTHCHECK --interval=10s --timeout=5s --start-period=60s --retries=6 \
    CMD bash -c 'exec 3<>/dev/tcp/127.0.0.1/8080 && printf "GET /api/v1/health HTTP/1.0\r\nHost: localhost\r\n\r\n" >&3 && head -n1 <&3 | grep -q " 200 "'
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "/app/app.jar"]
