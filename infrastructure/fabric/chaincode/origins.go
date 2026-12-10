package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

const originMigrationKey = "SYSTEM:ORIGIN-INDEX-V1"

type CarbonOrigin struct {
	OriginID         string `json:"originId"`
	ProjectID        string `json:"projectId"`
	Vintage          int    `json:"vintage"`
	IssuerMSP        string `json:"issuerMSP"`
	EvidenceHash     string `json:"evidenceHash"`
	RegistrationTxID string `json:"registrationTxId"`
	Simulated        bool   `json:"simulated"`
}

func originID(project string, vintage int) (string, error) {

	if !identifier.MatchString(project) {
		return "", fmt.Errorf("invalid project identifier")
	}

	if vintage < 2000 || vintage > 2100 {
		return "", fmt.Errorf("invalid vintage")
	}

	canonical := fmt.Sprintf(
		"CARBON-ORIGIN-V1|%s|%d",
		project,
		vintage,
	)

	digest := sha256.Sum256([]byte(canonical))

	return hex.EncodeToString(digest[:]), nil
}

func originKey(project string, vintage int) (string, error) {

	id, err := originID(project, vintage)

	if err != nil {
		return "", err
	}

	return "ORIGIN:" + id, nil
}

func sameOrigin(a, b *CarbonOrigin) bool {

	return a.OriginID == b.OriginID &&
		a.ProjectID == b.ProjectID &&
		a.Vintage == b.Vintage &&
		a.IssuerMSP == b.IssuerMSP &&
		a.EvidenceHash == b.EvidenceHash
}

func requireOriginIndex(
	ctx contractapi.TransactionContextInterface,
) error {

	data, err := ctx.GetStub().GetState(originMigrationKey)

	if err != nil {
		return err
	}

	if string(data) != "READY" {
		return fmt.Errorf("origin index migration required")
	}

	return nil
}

func reserveOrigin(
	ctx contractapi.TransactionContextInterface,
	issuer string,
	project string,
	vintage int,
	evidence string,
) error {

	if err := requireOriginIndex(ctx); err != nil {
		return err
	}

	id, err := originID(project, vintage)

	if err != nil {
		return err
	}

	key := "ORIGIN:" + id

	existing, err := ctx.GetStub().GetState(key)

	if err != nil {
		return err
	}

	if existing != nil {

		return fmt.Errorf(
			"carbon reduction already registered",
		)
	}

	record := CarbonOrigin{
		OriginID:         id,
		ProjectID:        project,
		Vintage:          vintage,
		IssuerMSP:        issuer,
		EvidenceHash:     evidence,
		RegistrationTxID: ctx.GetStub().GetTxID(),
		Simulated:        true,
	}

	data, err := json.Marshal(record)

	if err != nil {
		return err
	}

	return ctx.GetStub().PutState(key, data)
}

func (c *CarbonContract) GetCarbonOrigin(
	ctx contractapi.TransactionContextInterface,
	project string,
	vintage int,
) (*CarbonOrigin, error) {

	if _, err := callerMSP(ctx); err != nil {
		return nil, err
	}

	if err := requireOriginIndex(ctx); err != nil {
		return nil, err
	}

	key, err := originKey(project, vintage)

	if err != nil {
		return nil, err
	}

	data, err := ctx.GetStub().GetState(key)

	if err != nil {
		return nil, err
	}

	if data == nil {
		return nil, fmt.Errorf("carbon origin not registered")
	}

	var record CarbonOrigin

	if err := json.Unmarshal(data, &record); err != nil {
		return nil, err
	}

	return &record, nil
}

func (c *CarbonContract) MigrateOriginIndex(
	ctx contractapi.TransactionContextInterface,
) (int, error) {

	if _, err := callerMSP(ctx); err != nil {
		return 0, err
	}

	if err := requireAdmin(ctx); err != nil {
		return 0, err
	}

	marker, err := ctx.GetStub().GetState(originMigrationKey)

	if err != nil {
		return 0, err
	}

	if marker != nil {
		return 0, fmt.Errorf("origin index already migrated")
	}

	records := make(map[string]*CarbonOrigin)
	keys := make([]string, 0)

	add := func(
		project string,
		vintage int,
		issuer string,
		evidence string,
	) error {

		if !validRegistry(issuer) ||
			!hashPattern.MatchString(evidence) {

			return fmt.Errorf("invalid historical origin")
		}

		id, err := originID(project, vintage)

		if err != nil {
			return err
		}

		record := &CarbonOrigin{
			OriginID:         id,
			ProjectID:        project,
			Vintage:          vintage,
			IssuerMSP:        issuer,
			EvidenceHash:     evidence,
			RegistrationTxID: ctx.GetStub().GetTxID(),
			Simulated:        true,
		}

		if existing, found := records[id]; found {

			if !sameOrigin(existing, record) {

				return fmt.Errorf(
					"historical origin conflict: %s",
					project,
				)
			}

			return nil
		}

		records[id] = record
		keys = append(keys, id)

		return nil
	}

	credits, err := ctx.GetStub().GetStateByRange(
		"CREDIT:", "CREDIT;",
	)

	if err != nil {
		return 0, err
	}

	defer credits.Close()

	for credits.HasNext() {

		item, err := credits.Next()

		if err != nil {
			return 0, err
		}

		var credit CarbonCredit

		if err := json.Unmarshal(item.Value, &credit); err != nil {
			return 0, err
		}

		if err := add(
			credit.ProjectID,
			credit.Vintage,
			credit.OriginRegistry,
			credit.EvidenceHash,
		); err != nil {

			return 0, err
		}
	}

	approvals, err := ctx.GetStub().GetStateByRange(
		"VERIFICATION:", "VERIFICATION;",
	)

	if err != nil {
		return 0, err
	}

	defer approvals.Close()

	for approvals.HasNext() {

		item, err := approvals.Next()

		if err != nil {
			return 0, err
		}

		var record VerificationRecord

		if err := json.Unmarshal(item.Value, &record); err != nil {
			return 0, err
		}

		if err := add(
			record.ProjectID,
			record.Vintage,
			record.IssuerMSP,
			record.EvidenceHash,
		); err != nil {

			return 0, err
		}
	}

	for _, id := range keys {

		key := "ORIGIN:" + id

		existing, err := ctx.GetStub().GetState(key)

		if err != nil {
			return 0, err
		}

		if existing != nil {
			return 0, fmt.Errorf("origin index collision")
		}

		data, err := json.Marshal(records[id])

		if err != nil {
			return 0, err
		}

		if err := ctx.GetStub().PutState(key, data); err != nil {
			return 0, err
		}
	}

	if err := ctx.GetStub().PutState(
		originMigrationKey,
		[]byte("READY"),
	); err != nil {

		return 0, err
	}

	return len(keys), nil
}
