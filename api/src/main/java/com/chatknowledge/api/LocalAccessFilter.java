package com.chatknowledge.api;

import java.io.IOException;
import java.util.Locale;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(0)
class LocalAccessFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                    FilterChain chain) throws IOException, ServletException {
        String host = request.getHeader("Host");
        String origin = request.getHeader("Origin");
        response.setHeader("Cache-Control", "no-store");
        response.setHeader("X-Content-Type-Options", "nosniff");
        if (host == null || !host.matches("(?i)(127[.]0[.]0[.]1|localhost|\\[::1\\])(:[0-9]{1,5})?")
                || (origin != null && !origin.equalsIgnoreCase(request.getScheme() + "://" + host))
                || "cross-site".equals(request.getHeader("Sec-Fetch-Site"))) {
            response.sendError(403);
            return;
        }
        boolean upload = request.getContentType() != null &&
                request.getContentType().toLowerCase(Locale.ROOT).startsWith("multipart/form-data");
        boolean batch = "POST".equals(request.getMethod()) && "/api/jobs".equals(request.getRequestURI());
        long limit = upload ? 11L * 1024 * 1024 : (batch ? 256L * 1024 : 32768);
        if (request.getContentLengthLong() > limit) {
            response.sendError(413);
            return;
        }
        if (request.getHeader("Transfer-Encoding") != null && request.getContentLengthLong() < 0) {
            response.sendError(411);
            return;
        }
        chain.doFilter(request, response);
    }
}
