package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func validRequest() TransactionRequest {

	return TransactionRequest{
		Registry:       "org1",
		CreditID:       "CARBON-TEST-001",
		ProjectID:      "SOLAR-TEST-001",
		IssuerMSP:      "Org2MSP",
		DestinationMSP: "Org2MSP",
		QuantityKg:     1000,
		Vintage:        2026,
		EvidenceHash:   strings.Repeat("a", 64),
		Reason:         "Simulated retirement test",
	}
}

func TestTransactionOperationMapping(t *testing.T) {

	cases := []struct {
		operation string
		role      string
		function  string
	}{
		{"approve", "verifier", "ApproveVerification"},
		{"issue", "issuer", "IssueCredit"},
		{"transfer", "operator", "TransferCredit"},
		{"retire", "operator", "RetireCredit"},
	}

	for _, tc := range cases {

		req := validRequest()

		req.Operation = tc.operation

		plan, err := buildTransactionPlan(req)

		if err != nil {

			t.Fatal(err)
		}

		if plan.Role != tc.role ||
			plan.Function != tc.function {

			t.Fatal("incorrect signer selection")
		}
	}
}

func TestTransactionValidation(t *testing.T) {

	cases := []struct {
		name   string
		modify func(*TransactionRequest)
	}{
		{
			"unknown operation",
			func(r *TransactionRequest) {
				r.Operation = "MigrateOriginIndex"
			},
		},
		{
			"invalid registry",
			func(r *TransactionRequest) {
				r.Registry = "unknown"
			},
		},
		{
			"invalid quantity",
			func(r *TransactionRequest) {
				r.QuantityKg = -1
			},
		},
		{
			"invalid hash",
			func(r *TransactionRequest) {
				r.EvidenceHash = "bad"
			},
		},
		{
			"self verification",
			func(r *TransactionRequest) {
				r.Operation = "approve"
				r.IssuerMSP = "Org1MSP"
			},
		},
		{
			"self transfer",
			func(r *TransactionRequest) {
				r.Operation = "transfer"
				r.DestinationMSP = "Org1MSP"
			},
		},
		{
			"invalid retirement",
			func(r *TransactionRequest) {
				r.Operation = "retire"
				r.Reason = ""
			},
		},
	}

	for _, tc := range cases {

		t.Run(tc.name, func(t *testing.T) {

			req := validRequest()

			req.Operation = "issue"

			tc.modify(&req)

			if _, err := buildTransactionPlan(req); err == nil {

				t.Fatal("invalid request accepted")
			}
		})
	}
}

func TestUnknownSignerOverrideRejected(t *testing.T) {

	service := &WriteService{}

	req := httptest.NewRequest(
		"POST",
		"/v1/transactions",
		strings.NewReader(`{
            "operation":"issue",
            "registry":"org1",
            "role":"admin"
        }`),
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(response, req)

	if response.Code != http.StatusBadRequest {

		t.Fatal("caller-supplied signer accepted")
	}
}

func TestWriteServiceMethodRestriction(t *testing.T) {

	service := &WriteService{}

	req := httptest.NewRequest(
		"GET",
		"/v1/transactions",
		nil,
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(response, req)

	if response.Code != http.StatusMethodNotAllowed {

		t.Fatal("invalid HTTP method accepted")
	}
}

func TestUnknownOperationRejected(t *testing.T) {

	service := &WriteService{}

	req := httptest.NewRequest(
		"POST",
		"/v1/transactions",
		strings.NewReader(`{
            "operation":"MigrateOriginIndex",
            "registry":"org1"
        }`),
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(response, req)

	if response.Code != http.StatusBadRequest {

		t.Fatal("arbitrary chaincode invocation accepted")
	}
}
