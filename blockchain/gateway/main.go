package main

import (
	"crypto/sha256"
	"crypto/x509"
	"encoding/json"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"time"

	"github.com/hyperledger/fabric-gateway/pkg/client"
	"github.com/hyperledger/fabric-gateway/pkg/identity"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials"
)

func required(name string) string {
	value := os.Getenv(name)
	if value == "" {
		log.Fatalf("Missing configuration: %s", name)
	}
	return value
}

func singleFile(directory string) ([]byte, error) {
	entries, err := os.ReadDir(directory)
	if err != nil {
		return nil, err
	}

	files := make([]string, 0)

	for _, entry := range entries {
		if entry.Type().IsRegular() {
			files = append(files, entry.Name())
		}
	}

	if len(files) != 1 {
		return nil, fmt.Errorf(
			"expected one identity file in %s",
			directory,
		)
	}

	return os.ReadFile(
		filepath.Join(directory, files[0]),
	)
}

func run() error {
	if len(os.Args) == 2 && os.Args[1] == "certificate-fingerprint" {
		certPEM, err := singleFile(
			filepath.Join(required("FABRIC_MSP_PATH"), "signcerts"),
		)
		if err != nil {
			return err
		}

		cert, err := identity.CertificateFromPEM(certPEM)
		if err != nil {
			return err
		}

		return json.NewEncoder(os.Stdout).Encode(
			fmt.Sprintf("%x", sha256.Sum256(cert.Raw)),
		)
	}

	if len(os.Args) < 2 {
		return fmt.Errorf("operation required")
	}

	type operation struct {
		transaction string
		arguments   int
		write       bool
	}

	operations := map[string]operation{
		"registry-conflicts": {"GetRegistryConflicts", 3, false},
		"anchor-evidence":    {"AnchorEvidence", 2, true},
		"read-anchor":        {"ReadEvidenceAnchor", 1, false},
		"read":               {"ReadCredit", 1, false},
		"history":            {"GetCreditHistory", 1, false},
		"duplicate":          {"CheckDuplicate", 3, false},
		"register-operator":  {"RegisterOperator", 0, true},
		"operator-id":        {"RegisterOperator", 0, false},
		"issue":              {"IssueCredit", 4, true},
		"transfer":           {"TransferCredit", 2, true},
		"retire":             {"RetireCredit", 2, true},
		"standard":           {"RegisterStandard", 3, true},
		"verification":       {"RegisterVerification", 9, true},
		"registry":           {"RegisterRegistryRecord", 7, true},
	}

	op, ok := operations[os.Args[1]]

	if !ok || len(os.Args[2:]) != op.arguments {
		return fmt.Errorf("unsupported operation or argument count")
	}

	msp := required("FABRIC_MSP_ID")
	mspPath := required("FABRIC_MSP_PATH")
	endpoint := required("FABRIC_PEER_ENDPOINT")
	peerName := required("FABRIC_PEER_NAME")
	tlsPath := required("FABRIC_TLS_CERT")
	channel := required("FABRIC_CHANNEL")
	chaincode := required("FABRIC_CHAINCODE")

	tlsPEM, err := os.ReadFile(tlsPath)
	if err != nil {
		return err
	}

	pool := x509.NewCertPool()

	if !pool.AppendCertsFromPEM(tlsPEM) {
		return fmt.Errorf("invalid peer TLS certificate")
	}

	connection, err := grpc.NewClient(
		endpoint,
		grpc.WithTransportCredentials(
			credentials.NewClientTLSFromCert(
				pool,
				peerName,
			),
		),
	)
	if err != nil {
		return err
	}
	defer connection.Close()

	certPEM, err := singleFile(
		filepath.Join(mspPath, "signcerts"),
	)
	if err != nil {
		return err
	}

	certificate, err :=
		identity.CertificateFromPEM(certPEM)

	if err != nil {
		return err
	}

	id, err := identity.NewX509Identity(
		msp,
		certificate,
	)
	if err != nil {
		return err
	}

	keyPEM, err := singleFile(
		filepath.Join(mspPath, "keystore"),
	)
	if err != nil {
		return err
	}

	privateKey, err :=
		identity.PrivateKeyFromPEM(keyPEM)

	if err != nil {
		return err
	}

	sign, err := identity.NewPrivateKeySign(
		privateKey,
	)
	if err != nil {
		return err
	}

	gateway, err := client.Connect(
		id,
		client.WithSign(sign),
		client.WithClientConnection(connection),
		client.WithEvaluateTimeout(10*time.Second),
		client.WithEndorseTimeout(15*time.Second),
		client.WithSubmitTimeout(10*time.Second),
		client.WithCommitStatusTimeout(60*time.Second),
	)
	if err != nil {
		return err
	}
	defer gateway.Close()

	contract := gateway.
		GetNetwork(channel).
		GetContract(chaincode)

	if op.write {
		result, commit, err := contract.SubmitAsync(
			op.transaction,
			client.WithArguments(os.Args[2:]...),
		)
		if err != nil {
			return err
		}

		status, err := commit.Status()
		if err != nil {
			return err
		}

		if !status.Successful {
			return fmt.Errorf(
				"transaction %s failed: %s",
				status.TransactionID,
				status.Code,
			)
		}

		return json.NewEncoder(os.Stdout).Encode(
			map[string]interface{}{
				"transaction_id": status.TransactionID,
				"block_number":   status.BlockNumber,
				"status":         status.Code.String(),
				"result":         string(result),
			},
		)
	}

	result, err := contract.EvaluateTransaction(
		op.transaction,
		os.Args[2:]...,
	)
	if err != nil {
		return err
	}

	if json.Valid(result) {
		fmt.Println(string(result))
		return nil
	}

	if os.Args[1] == "operator-id" {
		return json.NewEncoder(os.Stdout).Encode(
			string(result),
		)
	}

	return fmt.Errorf("invalid ledger response")
}

func main() {
	if err := run(); err != nil {
		log.Fatal(err)
	}
}
