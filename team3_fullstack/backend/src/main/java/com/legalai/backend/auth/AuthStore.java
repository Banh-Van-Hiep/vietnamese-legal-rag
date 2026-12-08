package com.legalai.backend.auth;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Repository;

/** Accounts and server-side sessions. Only SHA-256 hashes of session tokens are stored. */
@Repository
@Profile("rag")
public class AuthStore {
    record Account(long id, String email, String passwordHash) { }
    private final JdbcTemplate jdbc;

    public AuthStore(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    /** Throws DuplicateKeyException when the email is already registered. */
    long createUser(String email, String passwordHash, Instant now) {
        var key = new GeneratedKeyHolder();
        jdbc.update(connection -> {
            var statement = connection.prepareStatement(
                    "INSERT INTO app_users(email,password_hash,created_at) VALUES(?,?,?)", new String[] {"id"});
            statement.setString(1, email); statement.setString(2, passwordHash); statement.setTimestamp(3, Timestamp.from(now));
            return statement;
        }, key);
        return Objects.requireNonNull(key.getKey()).longValue();
    }

    Optional<Account> account(String email) {
        return jdbc.query("SELECT id,email,password_hash FROM app_users WHERE email=?",
                (r, n) -> new Account(r.getLong("id"), r.getString("email"), r.getString("password_hash")), email).stream().findFirst();
    }

    void createSession(String tokenHash, long user, Instant now, Instant expires) {
        jdbc.update("INSERT INTO app_sessions(token_hash,user_id,created_at,expires_at) VALUES(?,?,?,?)",
                tokenHash, user, Timestamp.from(now), Timestamp.from(expires));
    }

    Optional<AuthUser> session(String tokenHash, Instant now) {
        return jdbc.query("SELECT u.id,u.email FROM app_sessions s JOIN app_users u ON u.id=s.user_id"
                + " WHERE s.token_hash=? AND s.expires_at>?", (r, n) -> new AuthUser(r.getLong("id"), r.getString("email")),
                tokenHash, Timestamp.from(now)).stream().findFirst();
    }

    void deleteSession(String tokenHash) { jdbc.update("DELETE FROM app_sessions WHERE token_hash=?", tokenHash); }

    void deleteExpiredSessions(Instant now) { jdbc.update("DELETE FROM app_sessions WHERE expires_at<=?", Timestamp.from(now)); }
}
