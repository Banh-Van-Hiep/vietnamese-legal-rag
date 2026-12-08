package com.legalai.backend;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

/** Accounts, sessions, per-account isolation and rate limits through the public API (ADR 0006). */
@ActiveProfiles({"rag", "rag-test"})
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = {
        "spring.datasource.url=jdbc:h2:mem:authapi;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
        "app.rag.base-url=http://127.0.0.1:1",
        "app.auth.login-failures=3",
        "app.auth.chat-per-minute=2"})
class AuthApiTests {
    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final String PASSWORD = "test-password-1";
    @Value("${local.server.port}") private int port;
    @Autowired private JdbcTemplate jdbc;
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(2)).build();

    /** Registers (or signs in, if the email exists) and returns the "legal_session=..." cookie pair. */
    static String register(HttpClient client, int port, String email) {
        try {
            String body = "{\"email\":\"" + email + "\",\"password\":\"" + PASSWORD + "\"}";
            var response = client.send(json(port, "/api/v1/auth/register", body, null), HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() == 409) {
                response = client.send(json(port, "/api/v1/auth/login", body, null), HttpResponse.BodyHandlers.ofString());
            }
            if (response.statusCode() != 201 && response.statusCode() != 200) {
                throw new IllegalStateException("Cannot sign in test account: " + response.statusCode() + " " + response.body());
            }
            return response.headers().firstValue("Set-Cookie").orElseThrow().split(";", 2)[0];
        } catch (java.io.IOException e) { throw new IllegalStateException(e); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new IllegalStateException(e); }
    }
    private static HttpRequest json(int port, String path, String body, String cookie) {
        var builder = HttpRequest.newBuilder(URI.create("http://localhost:" + port + path)).timeout(Duration.ofSeconds(8))
                .header("Content-Type", "application/json");
        if (cookie != null) { builder.header("Cookie", cookie); }
        return builder.POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8)).build();
    }
    private HttpResponse<String> post(String path, String body, String cookie) throws Exception {
        return client.send(json(port, path, body, cookie), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }
    private HttpResponse<String> get(String path, String cookie) throws Exception {
        var builder = HttpRequest.newBuilder(URI.create("http://localhost:" + port + path)).timeout(Duration.ofSeconds(8));
        if (cookie != null) { builder.header("Cookie", cookie); }
        return client.send(builder.GET().build(), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }
    private HttpResponse<String> delete(String path, String cookie) throws Exception {
        return client.send(HttpRequest.newBuilder(URI.create("http://localhost:" + port + path)).header("Cookie", cookie)
                .DELETE().build(), HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }
    private static String credentials(String email, String password) {
        return JSON.writeValueAsString(java.util.Map.of("email", email, "password", password));
    }
    private static String code(HttpResponse<String> response) {
        return JSON.readTree(response.body()).get("error").get("code").asString();
    }
    private static String email() { return "user-" + UUID.randomUUID() + "@example.com"; }
    private static String chat(String question) {
        return "{\"question\":\"" + question + "\",\"clientRequestId\":\"" + UUID.randomUUID() + "\"}";
    }

    @Test void registerNormalizesEmailSetsStrictHttpOnlyCookieAndNeverEchoesSecrets() throws Exception {
        String email = email();
        var response = post("/api/v1/auth/register", credentials("  " + email.toUpperCase() + " ", PASSWORD), null);
        assertEquals(201, response.statusCode(), response.body());
        assertEquals(email, JSON.readTree(response.body()).get("email").asString());
        assertEquals(1, JSON.readTree(response.body()).size());
        String setCookie = response.headers().firstValue("Set-Cookie").orElseThrow();
        for (String part : new String[] {"legal_session=", "HttpOnly", "SameSite=Strict", "Path=/api/", "Max-Age=604800"}) {
            assertTrue(setCookie.contains(part), setCookie);
        }
        assertFalse(setCookie.contains("Secure"), "plain HTTP request must not get a Secure cookie");
        String cookie = setCookie.split(";", 2)[0];
        assertFalse(response.body().contains(PASSWORD)); assertFalse(response.body().contains(cookie.substring("legal_session=".length())));
        var me = get("/api/v1/auth/me", cookie);
        assertEquals(200, me.statusCode()); assertEquals(email, JSON.readTree(me.body()).get("email").asString());
        String stored = jdbc.queryForObject("SELECT password_hash FROM app_users WHERE email=?", String.class, email);
        assertTrue(stored.startsWith("$2"), "password stored as BCrypt"); assertFalse(stored.contains(PASSWORD));
        assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM app_sessions WHERE token_hash=?", Integer.class,
                cookie.substring("legal_session=".length())), "raw token is never stored");
    }
    @Test void httpsBehindProxyGetsSecureCookie() throws Exception {
        var request = HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/api/v1/auth/register"))
                .header("Content-Type", "application/json").header("X-Forwarded-Proto", "https")
                .POST(HttpRequest.BodyPublishers.ofString(credentials(email(), PASSWORD))).build();
        var response = client.send(request, HttpResponse.BodyHandlers.ofString());
        assertEquals(201, response.statusCode());
        assertTrue(response.headers().firstValue("Set-Cookie").orElseThrow().contains("Secure"));
    }
    @Test void duplicateEmailIgnoringCaseIsRejected() throws Exception {
        String email = email();
        assertEquals(201, post("/api/v1/auth/register", credentials(email, PASSWORD), null).statusCode());
        var again = post("/api/v1/auth/register", credentials(email.toUpperCase(), "another-password"), null);
        assertEquals(409, again.statusCode()); assertEquals("EMAIL_TAKEN", code(again));
    }
    @Test void invalidRegistrationInputIs400() throws Exception {
        for (String body : new String[] {credentials("not-an-email", PASSWORD), credentials(email(), "short7!"),
                credentials(email(), "x".repeat(65)), credentials(email(), "đ".repeat(40)),
                "{\"email\":\"" + email() + "\",\"password\":\"" + PASSWORD + "\",\"role\":\"admin\"}",
                "{\"email\":\"" + email() + "\"}", "[]"}) {
            var response = post("/api/v1/auth/register", body, null);
            assertEquals(400, response.statusCode(), body); assertEquals("INVALID_REQUEST", code(response));
        }
    }
    @Test void loginChecksPasswordWithSameErrorForUnknownEmail() throws Exception {
        String email = email();
        register(client, port, email);
        var wrong = post("/api/v1/auth/login", credentials(email, "wrong-password"), null);
        var unknown = post("/api/v1/auth/login", credentials(email(), PASSWORD), null);
        for (var response : java.util.List.of(wrong, unknown)) {
            assertEquals(401, response.statusCode()); assertEquals("INVALID_CREDENTIALS", code(response));
            assertTrue(response.headers().firstValue("Set-Cookie").isEmpty());
        }
        var ok = post("/api/v1/auth/login", credentials(email.toUpperCase(), PASSWORD), null);
        assertEquals(200, ok.statusCode(), ok.body());
        assertEquals(200, get("/api/v1/auth/me", ok.headers().firstValue("Set-Cookie").orElseThrow().split(";", 2)[0]).statusCode());
    }
    @Test void repeatedLoginFailuresAreRateLimitedEvenWithTheRightPassword() throws Exception {
        String email = email();
        register(client, port, email);
        for (int i = 0; i < 3; i++) { assertEquals(401, post("/api/v1/auth/login", credentials(email, "wrong-" + i), null).statusCode()); }
        var limited = post("/api/v1/auth/login", credentials(email, PASSWORD), null);
        assertEquals(429, limited.statusCode()); assertEquals("RATE_LIMITED", code(limited));
        assertTrue(JSON.readTree(limited.body()).get("error").get("retryable").asBoolean());
    }
    @Test void logoutAndExpiryEndTheSession() throws Exception {
        String cookie = register(client, port, email());
        var logout = post("/api/v1/auth/logout", "", cookie);
        assertEquals(204, logout.statusCode());
        assertTrue(logout.headers().firstValue("Set-Cookie").orElseThrow().contains("Max-Age=0"));
        assertEquals(401, get("/api/v1/auth/me", cookie).statusCode());
        assertEquals(401, get("/api/v1/conversations", cookie).statusCode());
        String expiring = register(client, port, email());
        jdbc.update("UPDATE app_sessions SET expires_at=?", Timestamp.from(Instant.now().minusSeconds(1)));
        var expired = get("/api/v1/conversations", expiring);
        assertEquals(401, expired.statusCode()); assertEquals("UNAUTHENTICATED", code(expired));
    }
    @Test void everyPublicApiExceptAuthAndHealthNeedsASession() throws Exception {
        for (String cookie : new String[] {null, "legal_session=forged-token", "legal_session=" + "A".repeat(43)}) {
            for (var response : java.util.List.of(get("/api/v1/conversations", cookie), get("/api/v1/conversations/1", cookie),
                    get("/api/v1/conversations/1/messages", cookie), get("/api/v1/documents/doc?articleId=art", cookie),
                    get("/api/v1/auth/me", cookie), post("/api/v1/chat/stream", chat("Q"), cookie),
                    post("/api/v1/conversations", "{\"title\":\"T\"}", cookie))) {
                assertEquals(401, response.statusCode(), response.body());
                assertEquals("UNAUTHENTICATED", code(response));
            }
        }
        assertEquals(200, get("/api/v1/health", null).statusCode());
        var preflight = client.send(HttpRequest.newBuilder(URI.create("http://localhost:" + port + "/api/v1/conversations"))
                .header("Origin", "http://localhost:5173").header("Access-Control-Request-Method", "GET")
                .method("OPTIONS", HttpRequest.BodyPublishers.noBody()).build(), HttpResponse.BodyHandlers.ofString());
        assertEquals(200, preflight.statusCode());
        assertEquals("true", preflight.headers().firstValue("Access-Control-Allow-Credentials").orElseThrow());
    }
    @Test void accountsOnlySeeAndChangeTheirOwnConversations() throws Exception {
        String alice = register(client, port, email()), bob = register(client, port, email());
        var created = post("/api/v1/conversations", "{\"title\":\"Riêng của Alice\"}", alice);
        assertEquals(201, created.statusCode(), created.body());
        long id = JSON.readTree(created.body()).get("id").asLong();
        JsonNode bobList = JSON.readTree(get("/api/v1/conversations", bob).body());
        assertEquals(0, bobList.size());
        for (var response : java.util.List.of(get("/api/v1/conversations/" + id, bob), get("/api/v1/conversations/" + id + "/messages", bob),
                delete("/api/v1/conversations/" + id, bob))) {
            assertEquals(404, response.statusCode()); assertEquals("CONVERSATION_NOT_FOUND", code(response));
        }
        var bobAsks = post("/api/v1/chat/stream", "{\"question\":\"Q\",\"clientRequestId\":\"" + UUID.randomUUID()
                + "\",\"conversationId\":" + id + "}", bob);
        assertEquals(404, bobAsks.statusCode()); assertEquals("CONVERSATION_NOT_FOUND", code(bobAsks));
        JsonNode aliceList = JSON.readTree(get("/api/v1/conversations", alice).body());
        assertEquals(1, aliceList.size()); assertEquals("Riêng của Alice", aliceList.get(0).get("title").asString());
        assertEquals(204, delete("/api/v1/conversations/" + id, alice).statusCode());
    }
    @Test void questionsPerAccountAreRateLimited() throws Exception {
        String cookie = register(client, port, email()), other = register(client, port, email());
        for (int i = 0; i < 2; i++) {
            var accepted = post("/api/v1/chat/stream", chat("rate-" + i), cookie);
            assertEquals(200, accepted.statusCode(), accepted.body()); // AI is unreachable: the SSE ends with an error frame
        }
        var limited = post("/api/v1/chat/stream", chat("rate-3"), cookie);
        assertEquals(429, limited.statusCode()); assertEquals("RATE_LIMITED", code(limited));
        assertEquals(200, post("/api/v1/chat/stream", chat("other-account"), other).statusCode());
    }
}
