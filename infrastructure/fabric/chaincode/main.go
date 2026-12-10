package main

import (
	"encoding/json"
	"fmt"
	"regexp"
	"strings"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/contractapi"
)

type CarbonContract struct {
	contractapi.Contract
}

type CarbonCredit struct {
	VerificationPolicyID string `json:"verificationPolicyId"`
	VerifierMSP          string `json:"verifierMSP"`
	VerificationTxID     string `json:"verificationTxId"`

	ID               string `json:"id"`
	ProjectID        string `json:"projectId"`
	OriginRegistry   string `json:"originRegistry"`
	OwnerMSP         string `json:"ownerMSP"`
	QuantityKgCO2e   int64  `json:"quantityKgCO2e"`
	Vintage          int    `json:"vintage"`
	EvidenceHash     string `json:"evidenceHash"`
	Status           string `json:"status"`
	IssuedAt         string `json:"issuedAt"`
	UpdatedAt        string `json:"updatedAt"`
	RetiredAt        string `json:"retiredAt"`
	RetirementReason string `json:"retirementReason"`
	TransactionID    string `json:"transactionId"`
	Simulated        bool   `json:"simulated"`
}

type HistoryRecord struct {
	TransactionID string        `json:"transactionId"`
	Timestamp     string        `json:"timestamp"`
	Deleted       bool          `json:"deleted"`
	Credit        *CarbonCredit `json:"credit"`
}

var identifier = regexp.MustCompile(
	`^[A-Z0-9][A-Z0-9_-]{2,79}$`,
)

var hashPattern = regexp.MustCompile(
	`^[a-f0-9]{64}$`,
)

func validRegistry(msp string) bool {

	return msp == "Org1MSP" || msp == "Org2MSP"
}

func callerMSP(
	ctx contractapi.TransactionContextInterface,
) (string, error) {

	msp, err := ctx.GetClientIdentity().GetMSPID()

	if err != nil {
		return "", err
	}

	if !validRegistry(msp) {
		return "", fmt.Errorf("unauthorized organization")
	}

	return msp, nil
}

func requireAdmin(
	ctx contractapi.TransactionContextInterface,
) error {

	identity := ctx.GetClientIdentity()

	cert, err := identity.GetX509Certificate()

	if err != nil {
		return err
	}

	if cert == nil {
		return fmt.Errorf("X509 identity required")
	}

	for _, ou := range cert.Subject.OrganizationalUnit {

		if ou == "admin" {
			return nil
		}
	}

	return fmt.Errorf("registry administrator required")
}

func txTime(
	ctx contractapi.TransactionContextInterface,
) (string, error) {

	ts, err := ctx.GetStub().GetTxTimestamp()

	if err != nil {
		return "", err
	}

	return time.Unix(
		ts.Seconds,
		int64(ts.Nanos),
	).UTC().Format(time.RFC3339Nano), nil
}

func creditKey(id string) (string, error) {

	if !identifier.MatchString(id) {
		return "", fmt.Errorf("invalid credit identifier")
	}

	return "CREDIT:" + id, nil
}

func validateIssue(
	id string,
	project string,
	quantity int64,
	vintage int,
	evidence string,
) error {

	if !identifier.MatchString(id) {

		return fmt.Errorf("invalid credit identifier")
	}

	if !identifier.MatchString(project) {

		return fmt.Errorf("invalid project identifier")
	}

	if quantity <= 0 || quantity > 1000000000 {

		return fmt.Errorf("invalid credit quantity")
	}

	if vintage < 2000 || vintage > 2100 {

		return fmt.Errorf("invalid credit vintage")
	}

	if !hashPattern.MatchString(evidence) {

		return fmt.Errorf(
			"evidence must be a lowercase SHA-256 digest",
		)
	}

	return nil
}

func validateTransfer(
	credit *CarbonCredit,
	caller string,
	destination string,
) error {

	if credit.Status != "ACTIVE" {
		return fmt.Errorf("credit is not active")
	}

	if credit.OwnerMSP != caller {
		return fmt.Errorf("caller is not the credit owner")
	}

	if !validRegistry(destination) {
		return fmt.Errorf("invalid destination registry")
	}

	if destination == caller {
		return fmt.Errorf("destination already owns credit")
	}

	return nil
}

func validateRetirement(
	credit *CarbonCredit,
	caller string,
	reason string,
) error {

	if credit.Status != "ACTIVE" {
		return fmt.Errorf("credit is not active")
	}

	if credit.OwnerMSP != caller {
		return fmt.Errorf("caller is not the credit owner")
	}

	reason = strings.TrimSpace(reason)

	if len(reason) < 5 || len(reason) > 500 {
		return fmt.Errorf("invalid retirement reason")
	}

	return nil
}

func saveCredit(
	ctx contractapi.TransactionContextInterface,
	credit *CarbonCredit,
	event string,
) error {

	key, err := creditKey(credit.ID)

	if err != nil {
		return err
	}

	credit.TransactionID = ctx.GetStub().GetTxID()

	data, err := json.Marshal(credit)

	if err != nil {
		return err
	}

	if err := ctx.GetStub().PutState(key, data); err != nil {

		return err
	}

	return ctx.GetStub().SetEvent(event, data)
}

func (c *CarbonContract) IssueCredit(
	ctx contractapi.TransactionContextInterface,
	id string,
	projectID string,
	quantityKgCO2e int64,
	vintage int,
	evidenceHash string,
) (*CarbonCredit, error) {

	msp, err := callerMSP(ctx)

	if err != nil {
		return nil, err
	}

	if err := requireTransactionRole(ctx, "issuer"); err != nil {
		return nil, err
	}

	if err := validateIssue(
		id,
		projectID,
		quantityKgCO2e,
		vintage,
		evidenceHash,
	); err != nil {

		return nil, err
	}

	key, err := creditKey(id)

	if err != nil {
		return nil, err
	}

	existing, err := ctx.GetStub().GetState(key)

	if err != nil {
		return nil, err
	}

	if existing != nil {

		return nil, fmt.Errorf("credit already exists")
	}

	verification, err := c.consumeVerification(
		ctx,
		msp,
		projectID,
		quantityKgCO2e,
		vintage,
		evidenceHash,
	)

	if err != nil {
		return nil, err
	}

	timestamp, err := txTime(ctx)

	if err != nil {
		return nil, err
	}

	credit := &CarbonCredit{
		VerificationPolicyID: verification.PolicyID,
		VerifierMSP:          verification.VerifierMSP,
		VerificationTxID:     verification.TransactionID,

		ID:             id,
		ProjectID:      projectID,
		OriginRegistry: msp,
		OwnerMSP:       msp,
		QuantityKgCO2e: quantityKgCO2e,
		Vintage:        vintage,
		EvidenceHash:   evidenceHash,
		Status:         "ACTIVE",
		IssuedAt:       timestamp,
		UpdatedAt:      timestamp,
		Simulated:      true,
	}

	if err := saveCredit(
		ctx, credit, "CreditIssued",
	); err != nil {

		return nil, err
	}

	return credit, nil
}

func (c *CarbonContract) ReadCredit(
	ctx contractapi.TransactionContextInterface,
	id string,
) (*CarbonCredit, error) {

	if _, err := callerMSP(ctx); err != nil {

		return nil, err
	}

	key, err := creditKey(id)

	if err != nil {

		return nil, err
	}

	data, err := ctx.GetStub().GetState(key)

	if err != nil {

		return nil, err
	}

	if data == nil {

		return nil, fmt.Errorf("credit does not exist")
	}

	var credit CarbonCredit

	if err := json.Unmarshal(data, &credit); err != nil {

		return nil, err
	}

	return &credit, nil
}

func (c *CarbonContract) TransferCredit(
	ctx contractapi.TransactionContextInterface,
	id string,
	destinationMSP string,
) (*CarbonCredit, error) {

	caller, err := callerMSP(ctx)

	if err != nil {
		return nil, err
	}

	if err := requireTransactionRole(ctx, "operator"); err != nil {
		return nil, err
	}

	credit, err := c.ReadCredit(ctx, id)

	if err != nil {
		return nil, err
	}

	if err := validateTransfer(
		credit, caller, destinationMSP,
	); err != nil {

		return nil, err
	}

	timestamp, err := txTime(ctx)

	if err != nil {
		return nil, err
	}

	credit.OwnerMSP = destinationMSP
	credit.UpdatedAt = timestamp

	if err := saveCredit(
		ctx, credit, "CreditTransferred",
	); err != nil {

		return nil, err
	}

	return credit, nil
}

func (c *CarbonContract) RetireCredit(
	ctx contractapi.TransactionContextInterface,
	id string,
	reason string,
) (*CarbonCredit, error) {

	caller, err := callerMSP(ctx)

	if err != nil {
		return nil, err
	}

	if err := requireTransactionRole(ctx, "operator"); err != nil {
		return nil, err
	}

	credit, err := c.ReadCredit(ctx, id)

	if err != nil {
		return nil, err
	}

	if err := validateRetirement(
		credit, caller, reason,
	); err != nil {

		return nil, err
	}

	timestamp, err := txTime(ctx)

	if err != nil {
		return nil, err
	}

	credit.Status = "RETIRED"
	credit.RetiredAt = timestamp
	credit.UpdatedAt = timestamp
	credit.RetirementReason = strings.TrimSpace(reason)

	if err := saveCredit(
		ctx, credit, "CreditRetired",
	); err != nil {

		return nil, err
	}

	return credit, nil
}

func (c *CarbonContract) GetAllCredits(
	ctx contractapi.TransactionContextInterface,
) ([]*CarbonCredit, error) {

	if _, err := callerMSP(ctx); err != nil {

		return nil, err
	}

	iterator, err := ctx.GetStub().GetStateByRange(
		"CREDIT:",
		"CREDIT;",
	)

	if err != nil {
		return nil, err
	}

	defer iterator.Close()

	credits := make([]*CarbonCredit, 0)

	for iterator.HasNext() {

		item, err := iterator.Next()

		if err != nil {
			return nil, err
		}

		var credit CarbonCredit

		if err := json.Unmarshal(
			item.Value, &credit,
		); err != nil {

			return nil, err
		}

		credits = append(credits, &credit)
	}

	return credits, nil
}

func (c *CarbonContract) GetCreditHistory(
	ctx contractapi.TransactionContextInterface,
	id string,
) ([]HistoryRecord, error) {

	if _, err := callerMSP(ctx); err != nil {

		return nil, err
	}

	key, err := creditKey(id)

	if err != nil {
		return nil, err
	}

	iterator, err := ctx.GetStub().GetHistoryForKey(key)

	if err != nil {
		return nil, err
	}

	defer iterator.Close()

	history := make([]HistoryRecord, 0)

	for iterator.HasNext() {

		item, err := iterator.Next()

		if err != nil {
			return nil, err
		}

		record := HistoryRecord{
			TransactionID: item.TxId,
			Timestamp: time.Unix(
				item.Timestamp.Seconds,
				int64(item.Timestamp.Nanos),
			).UTC().Format(time.RFC3339Nano),
			Deleted: item.IsDelete,
		}

		if !item.IsDelete {

			var credit CarbonCredit

			if err := json.Unmarshal(
				item.Value, &credit,
			); err != nil {

				return nil, err
			}

			record.Credit = &credit
		}

		history = append(history, record)
	}

	return history, nil
}

func main() {

	chaincode, err := contractapi.NewChaincode(
		&CarbonContract{},
	)

	if err != nil {
		panic(err)
	}

	if err := chaincode.Start(); err != nil {

		panic(err)
	}
}
