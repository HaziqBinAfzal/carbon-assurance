package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	"github.com/hyperledger/fabric-gateway/pkg/client"
)

type TransactionRequest struct {
	Operation      string `json:"operation"`
	Registry       string `json:"registry"`
	CreditID       string `json:"creditId"`
	ProjectID      string `json:"projectId"`
	IssuerMSP      string `json:"issuerMSP"`
	DestinationMSP string `json:"destinationMSP"`
	QuantityKg     int64  `json:"quantityKg"`
	Vintage        int    `json:"vintage"`
	EvidenceHash   string `json:"evidenceHash"`
	Reason         string `json:"reason"`
}

type TransactionPlan struct {
	Role      string
	Function  string
	Arguments []string
}

type WriteService struct {
	Signers map[string]*Registry
}

func registryMSP(registry string) string {

	switch registry {

	case "org1":
		return "Org1MSP"

	case "org2":
		return "Org2MSP"

	default:
		return ""
	}
}

func knownMSP(msp string) bool {

	return msp == "Org1MSP" ||
		msp == "Org2MSP"
}

func buildTransactionPlan(
	req TransactionRequest,
) (TransactionPlan, error) {

	var plan TransactionPlan

	msp := registryMSP(req.Registry)

	if msp == "" {

		return plan, fmt.Errorf("invalid registry")
	}

	validEvidence := func() bool {

		return validID.MatchString(req.ProjectID) &&
			validHash.MatchString(req.EvidenceHash) &&
			req.QuantityKg > 0 &&
			req.QuantityKg <= 1000000000 &&
			req.Vintage >= 2000 &&
			req.Vintage <= 2100
	}

	switch req.Operation {

	case "approve":

		if !validEvidence() {

			return plan, fmt.Errorf(
				"invalid verification evidence",
			)
		}

		if !knownMSP(req.IssuerMSP) ||
			req.IssuerMSP == msp {

			return plan, fmt.Errorf(
				"independent verifier required",
			)
		}

		plan.Role = "verifier"
		plan.Function = "ApproveVerification"

		plan.Arguments = []string{
			req.IssuerMSP,
			req.ProjectID,
			strconv.FormatInt(req.QuantityKg, 10),
			strconv.Itoa(req.Vintage),
			req.EvidenceHash,
			"CARBON-DEMO-POLICY-V1",
		}

	case "issue":

		if !validID.MatchString(req.CreditID) ||
			!validEvidence() {

			return plan, fmt.Errorf(
				"invalid credit issuance",
			)
		}

		plan.Role = "issuer"
		plan.Function = "IssueCredit"

		plan.Arguments = []string{
			req.CreditID,
			req.ProjectID,
			strconv.FormatInt(req.QuantityKg, 10),
			strconv.Itoa(req.Vintage),
			req.EvidenceHash,
		}

	case "transfer":

		if !validID.MatchString(req.CreditID) ||
			!knownMSP(req.DestinationMSP) ||
			req.DestinationMSP == msp {

			return plan, fmt.Errorf(
				"invalid credit transfer",
			)
		}

		plan.Role = "operator"
		plan.Function = "TransferCredit"

		plan.Arguments = []string{
			req.CreditID,
			req.DestinationMSP,
		}

	case "retire":

		reason := strings.TrimSpace(req.Reason)

		if !validID.MatchString(req.CreditID) ||
			len(reason) < 5 ||
			len(reason) > 500 {

			return plan, fmt.Errorf(
				"invalid retirement request",
			)
		}

		plan.Role = "operator"
		plan.Function = "RetireCredit"

		plan.Arguments = []string{
			req.CreditID,
			reason,
		}

	default:

		return plan, fmt.Errorf(
			"unsupported transaction operation",
		)
	}

	return plan, nil
}

func (s *WriteService) submit(
	w http.ResponseWriter,
	r *http.Request,
) {

	r.Body = http.MaxBytesReader(
		w,
		r.Body,
		8192,
	)

	defer r.Body.Close()

	decoder := json.NewDecoder(r.Body)

	decoder.DisallowUnknownFields()

	var req TransactionRequest

	if err := decoder.Decode(&req); err != nil {

		failure(w, 400, "invalid transaction request")
		return
	}

	var trailing interface{}

	if err := decoder.Decode(&trailing); err != io.EOF {

		failure(w, 400, "unexpected request data")
		return
	}

	plan, err := buildTransactionPlan(req)

	if err != nil {

		failure(w, 400, err.Error())
		return
	}

	signer, exists := s.Signers[req.Registry+"-"+plan.Role]

	if !exists {

		failure(w, 503, "transaction signer unavailable")
		return
	}

	proposal, err := signer.Contract.NewProposal(
		plan.Function,
		client.WithArguments(plan.Arguments...),
		client.WithEndorsingOrganizations(
			"Org1MSP",
			"Org2MSP",
		),
	)

	if err != nil {

		log.Printf("proposal creation failed: %v", err)

		failure(w, 502, "proposal creation failed")
		return
	}

	txID := proposal.TransactionID()

	transaction, err := proposal.Endorse()

	if err != nil {

		log.Printf(
			"endorsement failed: tx=%s operation=%s error=%v",
			txID,
			req.Operation,
			err,
		)

		writeJSON(
			w,
			422,
			map[string]interface{}{
				"status":        "NOT_SUBMITTED",
				"transactionId": txID,
				"operation":     req.Operation,
				"message":       "Endorsement unsuccessful",
			},
		)

		return
	}

	commit, err := transaction.Submit()

	if err != nil {

		log.Printf(
			"submission outcome uncertain: tx=%s error=%v",
			txID,
			err,
		)

		writeJSON(
			w,
			503,
			map[string]interface{}{
				"status":        "UNKNOWN",
				"transactionId": txID,
				"message":       "Submission outcome uncertain; do not retry automatically",
			},
		)

		return
	}

	status, err := commit.Status()

	if err != nil {

		log.Printf(
			"commit status unavailable: tx=%s error=%v",
			txID,
			err,
		)

		writeJSON(
			w,
			503,
			map[string]interface{}{
				"status":        "UNKNOWN",
				"transactionId": txID,
				"message":       "Commit confirmation unavailable; reconcile before retrying",
			},
		)

		return
	}

	if !status.Successful {

		writeJSON(
			w,
			409,
			map[string]interface{}{
				"status":         "INVALID",
				"transactionId":  txID,
				"blockNumber":    status.BlockNumber,
				"validationCode": status.Code.String(),
			},
		)

		return
	}

	result := transaction.Result()

	var decoded interface{}

	if len(result) > 0 {

		if err := json.Unmarshal(
			result,
			&decoded,
		); err != nil {

			decoded = string(result)
		}
	}

	log.Printf(
		"transaction committed: tx=%s operation=%s registry=%s role=%s block=%d",
		txID,
		req.Operation,
		req.Registry,
		plan.Role,
		status.BlockNumber,
	)

	writeJSON(
		w,
		http.StatusOK,
		map[string]interface{}{
			"status":         "COMMITTED",
			"transactionId":  txID,
			"blockNumber":    status.BlockNumber,
			"validationCode": status.Code.String(),
			"operation":      req.Operation,
			"registry":       req.Registry,
			"signerRole":     plan.Role,
			"result":         decoded,
		},
	)
}

func (s *WriteService) routes() http.Handler {

	mux := http.NewServeMux()

	mux.HandleFunc(
		"GET /health",
		func(w http.ResponseWriter, r *http.Request) {

			writeJSON(
				w,
				200,
				map[string]interface{}{
					"status": "running",
					"mode":   "restricted-write",
				},
			)
		},
	)

	mux.HandleFunc(
		"GET /ready",
		func(w http.ResponseWriter, r *http.Request) {

			if len(s.Signers) != 6 {

				failure(w, 503, "signers unavailable")
				return
			}

			for name, signer := range s.Signers {

				_, err := signer.Contract.
					EvaluateTransaction(
						"GetVerificationPolicy",
					)

				if err != nil {

					log.Printf(
						"signer unavailable: %s: %v",
						name,
						err,
					)

					failure(w, 503, "signer unavailable")
					return
				}
			}

			writeJSON(
				w,
				200,
				map[string]interface{}{
					"status":  "ready",
					"mode":    "restricted-write",
					"signers": len(s.Signers),
				},
			)
		},
	)

	mux.HandleFunc(
		"POST /v1/transactions",
		s.submit,
	)

	return mux
}

func runWriteService() error {

	root := os.Getenv("CARBON_GATEWAY_RUNTIME")

	if root == "" {

		return fmt.Errorf(
			"CARBON_GATEWAY_RUNTIME is required",
		)
	}

	service := &WriteService{
		Signers: make(map[string]*Registry),
	}

	for org := 1; org <= 2; org++ {

		for _, role := range []string{
			"issuer",
			"verifier",
			"operator",
		} {

			name := fmt.Sprintf(
				"org%d-%s",
				org,
				role,
			)

			directory := filepath.Join(
				root,
				"transaction-identities",
				name,
			)

			signer, err := connectRegistryDirectory(
				directory,
				org,
			)

			if err != nil {

				return fmt.Errorf(
					"unable to initialize %s: %w",
					name,
					err,
				)
			}

			defer signer.Gateway.Close()
			defer signer.Connection.Close()

			service.Signers[name] = signer
		}
	}

	socket := filepath.Join(
		root,
		"write-run",
		"gateway.sock",
	)

	if _, err := os.Lstat(socket); err == nil {

		return fmt.Errorf(
			"write socket already exists",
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
		WriteTimeout:      90 * time.Second,
		IdleTimeout:       30 * time.Second,
		MaxHeaderBytes:    8192,
	}

	signals, stop := signal.NotifyContext(
		context.Background(),
		syscall.SIGTERM,
		syscall.SIGINT,
	)

	defer stop()

	go func() {

		<-signals.Done()

		ctx, cancel := context.WithTimeout(
			context.Background(),
			65*time.Second,
		)

		defer cancel()

		server.Shutdown(ctx)
	}()

	log.Printf(
		"Restricted write gateway ready: %s",
		socket,
	)

	err = server.Serve(listener)

	if err == http.ErrServerClosed {

		return nil
	}

	return err
}
