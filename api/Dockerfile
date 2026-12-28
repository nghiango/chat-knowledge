FROM eclipse-temurin:21-jdk AS build
WORKDIR /build
COPY gradle gradle
COPY gradlew settings.gradle build.gradle ./
COPY src src
RUN --mount=type=cache,target=/root/.gradle sh gradlew --no-daemon test bootJar

FROM eclipse-temurin:21-jre
WORKDIR /app
RUN mkdir /data && chown 10001:10001 /data
COPY --from=build /build/build/libs/api-*.jar /app/api.jar
USER 10001:10001
ENTRYPOINT ["java","-jar","/app/api.jar"]
