package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestInvalidRegistry(t *testing.T) {

	service := &Service{
		Registries: map[string]*Registry{},
	}

	request := httptest.NewRequest(
		"GET",
		"/v1/credits?registry=unknown",
		nil,
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(
		response,
		request,
	)

	if response.Code != http.StatusBadRequest {

		t.Fatal("unknown registry accepted")
	}
}

func TestInvalidCreditID(t *testing.T) {

	service := &Service{}

	request := httptest.NewRequest(
		"GET",
		"/v1/credits/invalid-id",
		nil,
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(
		response,
		request,
	)

	if response.Code != http.StatusBadRequest {

		t.Fatal("invalid credit identifier accepted")
	}
}

func TestInvalidOrigin(t *testing.T) {

	service := &Service{}

	request := httptest.NewRequest(
		"GET",
		"/v1/origins/SOLAR-DEMO-001/1900",
		nil,
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(
		response,
		request,
	)

	if response.Code != http.StatusBadRequest {

		t.Fatal("invalid vintage accepted")
	}
}

func TestInvalidEvidenceHash(t *testing.T) {

	service := &Service{}

	request := httptest.NewRequest(
		"GET",
		"/v1/verifications/Org1MSP/invalid",
		nil,
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(
		response,
		request,
	)

	if response.Code != http.StatusBadRequest {

		t.Fatal("invalid evidence hash accepted")
	}
}

func TestWriteOperationsBlocked(t *testing.T) {

	service := &Service{}

	for _, method := range []string{
		"POST",
		"PUT",
		"PATCH",
		"DELETE",
	} {

		request := httptest.NewRequest(
			method,
			"/v1/credits",
			nil,
		)

		response := httptest.NewRecorder()

		service.routes().ServeHTTP(
			response,
			request,
		)

		if response.Code != http.StatusMethodNotAllowed {

			t.Fatalf(
				"write method accepted: %s",
				method,
			)
		}
	}
}

func TestHealth(t *testing.T) {

	service := &Service{}

	request := httptest.NewRequest(
		"GET",
		"/health",
		nil,
	)

	response := httptest.NewRecorder()

	service.routes().ServeHTTP(
		response,
		request,
	)

	if response.Code != http.StatusOK {

		t.Fatal("health endpoint failed")
	}
}
