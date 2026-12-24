package com.education.rag.service;

import com.education.rag.client.PythonServiceClient;
import com.education.rag.dto.request.QueryRequest;
import com.education.rag.dto.response.QueryResponse;
import com.education.rag.entity.QueryLog;
import com.education.rag.entity.User;
import com.education.rag.exception.CustomExceptions.ResourceNotFoundException;
import com.education.rag.repository.QueryLogRepository;
import com.education.rag.repository.UserRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class QueryService {
    private final PythonServiceClient python;
    private final QueryLogRepository logs;
    private final UserRepository users;

    public QueryService(PythonServiceClient python, QueryLogRepository logs, UserRepository users) {
        this.python = python;
        this.logs = logs;
        this.users = users;
    }

    @Transactional
    public QueryResponse query(String email, QueryRequest request) {
        User user = users.findByEmail(email)
                .orElseThrow(() -> new ResourceNotFoundException("User not found"));

        long started = System.nanoTime();
        QueryResponse answer = python.query(
                request.question(), request.effectiveTopK(), user.getId(), request.sessionId());

        QueryLog log = new QueryLog();
        log.setUser(user);
        log.setQuestion(request.question());
        log.setAnswer(answer.answer());
        log.setResponseTimeMs((int) ((System.nanoTime() - started) / 1_000_000));
        logs.save(log);

        return new QueryResponse(answer.answer(), answer.sources(), answer.question(), log.getId());
    }
}