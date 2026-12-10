package main

import (
	"context"
	"crypto/x509"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"regexp"
	"strconv"
	"syscall"
	"time"

	"github.com/hyperledger/fabric-gateway/pkg/client"
	"github.com/hyperledger/fabric-gateway/pkg/identity"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials"
)

type Registry struct {
	Gateway    *client.Gateway
	Connection *grpc.ClientConn
	Contract   *client.Contract
}

type Service struct {
	Registries map[string]*Registry
}

var validID = regexp.MustCompile(
	`^[A-Z0-9][A-Z0-9_-]{2,79}$`,
)

var validHash = regexp.MustCompile(
	`^[a-f0-9]{64}$`,
)

func connectRegistry(
	root string,
	org int,
) (*Registry, error) {

	return connectRegistryDirectory(
		filepath.Join(root, fmt.Sprintf("org%d", org)),
		org,
	)
}

func connectRegistryDirectory(
	directory string,
	org int,
) (*Registry, error) {

	certificatePEM, err := os.ReadFile(
		filepath.Join(directory, "cert.pem"),
	)

	if err != nil {
		return nil, err
	}

	certificate, err := identity.CertificateFromPEM(
		certificatePEM,
	)

	if err != nil {
		return nil, err
	}

	for _, ou := range certificate.Subject.OrganizationalUnit {

		if ou == "admin" {

			return nil, fmt.Errorf(
				"administrator identities are forbidden",
			)
		}
	}

	id, err := identity.NewX509Identity(
		fmt.Sprintf("Org%dMSP", org),
		certificate,
	)

	if err != nil {
		return nil, err
	}

	privatePEM, err := os.ReadFile(
		filepath.Join(directory, "key.pem"),
	)

	if err != nil {
		return nil, err
	}

	privateKey, err := identity.PrivateKeyFromPEM(
		privatePEM,
	)

	if err != nil {
		return nil, err
	}

	sign, err := identity.NewPrivateKeySign(
		privateKey,
	)

	if err != nil {
		return nil, err
	}

	tlsPEM, err := os.ReadFile(
		filepath.Join(directory, "tls-ca.pem"),
	)

	if err != nil {
		return nil, err
	}

	roots := x509.NewCertPool()

	if !roots.AppendCertsFromPEM(tlsPEM) {

		return nil, fmt.Errorf("invalid TLS trust root")
	}

	endpoint := "localhost:7051"

	if org == 2 {
		endpoint = "localhost:9051"
	}

	serverName := fmt.Sprintf(
		"peer0.org%d.example.com",
		org,
	)

	tlsCredentials := credentials.NewClientTLSFromCert(
		roots,
		serverName,
	)

	connection, err := grpc.NewClient(
		endpoint,
		grpc.WithTransportCredentials(tlsCredentials),
	)

	if err != nil {
		return nil, err
	}

	gateway, err := client.Connect(
		id,
		client.WithSign(sign),
		client.WithClientConnection(connection),
		client.WithEvaluateTimeout(10*time.Second),
		client.WithEndorseTimeout(15*time.Second),
		client.WithSubmitTimeout(10*time.Second),
		client.WithCommitStatusTimeout(30*time.Second),
	)

	if err != nil {

		connection.Close()

		return nil, err
	}

	network := gateway.GetNetwork("carboncredits")

	return &Registry{
		Gateway:    gateway,
		Connection: connection,
		Contract:   network.GetContract("carboncredit"),
	}, nil
}

func writeJSON(
	w http.ResponseWriter,
	status int,
	value interface{},
) {

	w.Header().Set(
		"Content-Type",
		"application/json",
	)

	w.Header().Set(
		"Cache-Control",
		"no-store",
	)

	w.WriteHeader(status)

	json.NewEncoder(w).Encode(value)
}

func failure(
	w http.ResponseWriter,
	status int,
	message string,
) {

	writeJSON(
		w,
		status,
		map[string]string{
			"error": message,
		},
	)
}

func (s *Service) evaluate(
	w http.ResponseWriter,
	r *http.Request,
	function string,
	args ...string,
) {

	registry := r.URL.Query().Get("registry")

	if registry == "" {
		registry = "org1"
	}

	selected, exists := s.Registries[registry]

	if !exists {

		failure(
			w,
			http.StatusBadRequest,
			"invalid registry",
		)

		return
	}

	result, err := selected.Contract.EvaluateTransaction(
		function,
		args...,
	)

	if err != nil {

		log.Printf(
			"ledger evaluation failed: registry=%s function=%s error=%v",
			registry,
			function,
			err,
		)

		failure(
			w,
			http.StatusBadGateway,
			"ledger query failed",
		)

		return
	}

	if !json.Valid(result) {

		failure(
			w,
			http.StatusBadGateway,
			"invalid ledger response",
		)

		return
	}

	writeJSON(
		w,
		http.StatusOK,
		json.RawMessage(result),
	)
}

func (s *Service) routes() http.Handler {

	mux := http.NewServeMux()

	mux.HandleFunc(
		"GET /health",
		func(w http.ResponseWriter, r *http.Request) {

			writeJSON(
				w,
				http.StatusOK,
				map[string]string{
					"status": "running",
					"mode":   "read-only",
				},
			)
		},
	)

	mux.HandleFunc(
		"GET /ready",
		func(w http.ResponseWriter, r *http.Request) {

			for name, registry := range s.Registries {

				_, err := registry.Contract.EvaluateTransaction(
					"GetVerificationPolicy",
				)

				if err != nil {

					log.Printf(
						"registry readiness failed: %s: %v",
						name,
						err,
					)

					failure(
						w,
						http.StatusServiceUnavailable,
						"blockchain unavailable",
					)

					return
				}
			}

			writeJSON(
				w,
				http.StatusOK,
				map[string]interface{}{
					"status":     "ready",
					"registries": 2,
					"channel":    "carboncredits",
					"chaincode":  "carboncredit",
					"mode":       "read-only",
				},
			)
		},
	)

	mux.HandleFunc(
		"GET /v1/credits",
		func(w http.ResponseWriter, r *http.Request) {

			s.evaluate(w, r, "GetAllCredits")
		},
	)

	mux.HandleFunc(
		"GET /v1/credits/{id}",
		func(w http.ResponseWriter, r *http.Request) {

			id := r.PathValue("id")

			if !validID.MatchString(id) {

				failure(w, 400, "invalid credit identifier")

				return
			}

			s.evaluate(w, r, "ReadCredit", id)
		},
	)

	mux.HandleFunc(
		"GET /v1/credits/{id}/history",
		func(w http.ResponseWriter, r *http.Request) {

			id := r.PathValue("id")

			if !validID.MatchString(id) {

				failure(w, 400, "invalid credit identifier")

				return
			}

			s.evaluate(w, r, "GetCreditHistory", id)
		},
	)

	mux.HandleFunc(
		"GET /v1/policy",
		func(w http.ResponseWriter, r *http.Request) {

			s.evaluate(w, r, "GetVerificationPolicy")
		},
	)

	mux.HandleFunc(
		"GET /v1/origins/{project}/{vintage}",
		func(w http.ResponseWriter, r *http.Request) {

			project := r.PathValue("project")
			vintage := r.PathValue("vintage")

			year, err := strconv.Atoi(vintage)

			if err != nil ||
				year < 2000 ||
				year > 2100 ||
				!validID.MatchString(project) {

				failure(w, 400, "invalid carbon origin")

				return
			}

			s.evaluate(
				w,
				r,
				"GetCarbonOrigin",
				project,
				strconv.Itoa(year),
			)
		},
	)

	mux.HandleFunc(
		"GET /v1/verifications/{issuer}/{hash}",
		func(w http.ResponseWriter, r *http.Request) {

			issuer := r.PathValue("issuer")
			hash := r.PathValue("hash")

			if issuer != "Org1MSP" &&
				issuer != "Org2MSP" {

				failure(w, 400, "invalid issuer")

				return
			}

			if !validHash.MatchString(hash) {

				failure(w, 400, "invalid evidence hash")

				return
			}

			s.evaluate(
				w,
				r,
				"ReadVerification",
				issuer,
				hash,
			)
		},
	)

	return mux
}

func run() error {

	root := os.Getenv("CARBON_GATEWAY_RUNTIME")

	if root == "" {

		return fmt.Errorf(
			"CARBON_GATEWAY_RUNTIME is required",
		)
	}

	service := &Service{
		Registries: make(map[string]*Registry),
	}

	for org := 1; org <= 2; org++ {

		registry, err := connectRegistry(
			filepath.Join(root, "identities"),
			org,
		)

		if err != nil {
			return err
		}

		defer registry.Gateway.Close()
		defer registry.Connection.Close()

		service.Registries[fmt.Sprintf("org%d", org)] = registry
	}

	socket := filepath.Join(
		root,
		"run",
		"gateway.sock",
	)

	if _, err := os.Lstat(socket); err == nil {

		return fmt.Errorf(
			"socket already exists; inspect running gateway",
		)

	} else if !os.IsNotExist(err) {

		return err
	}

	listener, err := net.Listen("unix", socket)

	if err != nil {
		return err
	}

	defer listener.Close()
	defer os.Remove(socket)

	if err := os.Chmod(socket, 0660); err != nil {
		return err
	}

	server := &http.Server{
		Handler:           service.routes(),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      35 * time.Second,
		IdleTimeout:       30 * time.Second,
		MaxHeaderBytes:    8192,
	}

	signals, stop := signal.NotifyContext(
		context.Background(),
		syscall.SIGINT,
		syscall.SIGTERM,
	)

	defer stop()

	go func() {

		<-signals.Done()

		ctx, cancel := context.WithTimeout(
			context.Background(),
			10*time.Second,
		)

		defer cancel()

		server.Shutdown(ctx)
	}()

	log.Printf(
		"Carbon Fabric Gateway ready: %s",
		socket,
	)

	err = server.Serve(listener)

	if errors.Is(err, http.ErrServerClosed) {
		return nil
	}

	return err
}

func main() {

	if os.Getenv("CARBON_GATEWAY_MODE") == "write" {

		if err := runWriteService(); err != nil {
			log.Fatal(err)
		}

		return
	}

	if err := run(); err != nil {

		log.Fatal(err)
	}
}
