package main

import (
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

type OperatorIdentity struct {
	ID            string `json:"id"`
	MSP           string `json:"msp"`
	RegisteredAt  string `json:"registered_at"`
	TransactionID string `json:"transaction_id"`
}

func (c *CarbonContract) RegisterOperator(
	ctx contractapi.TransactionContextInterface,
) (string, error) {
	id, err := requireRole(ctx, CorporateMSP, "operator")
	if err != nil {
		return "", err
	}

	key, err := ledgerKey(ctx, "operator", CorporateMSP, id)
	if err != nil {
		return "", err
	}

	existing, err := readState[OperatorIdentity](ctx, key)
	if err != nil {
		return "", err
	}

	if existing != nil {
		return id, nil
	}

	timestamp, err := transactionTime(ctx)
	if err != nil {
		return "", err
	}

	err = writeState(ctx, key, OperatorIdentity{
		ID:            id,
		MSP:           CorporateMSP,
		RegisteredAt:  timestamp,
		TransactionID: ctx.GetStub().GetTxID(),
	})

	if err != nil {
		return "", err
	}

	return id, nil
}

func registeredOperator(
	ctx contractapi.TransactionContextInterface,
	id string,
) (*OperatorIdentity, error) {
	key, err := ledgerKey(ctx, "operator", CorporateMSP, id)
	if err != nil {
		return nil, err
	}

	operator, err := readState[OperatorIdentity](ctx, key)
	if err != nil {
		return nil, err
	}

	if operator == nil {
		return nil, fmt.Errorf("operator not registered")
	}

	return operator, nil
}

func (c *CarbonContract) TransferCredit(
	ctx contractapi.TransactionContextInterface,
	creditID string,
	recipientID string,
) error {
	credit, err := c.ReadCredit(ctx, creditID)
	if err != nil {
		return err
	}

	if err := requireOwner(ctx, credit); err != nil {
		return err
	}

	if credit.Status != StatusIssued {
		return fmt.Errorf("only active credits can be transferred")
	}

	if recipientID == credit.OwnerID {
		return fmt.Errorf("cannot transfer credit to current owner")
	}

	recipient, err := registeredOperator(ctx, recipientID)
	if err != nil {
		return err
	}

	timestamp, err := transactionTime(ctx)
	if err != nil {
		return err
	}

	credit.OwnerID = recipient.ID
	credit.OwnerMSP = recipient.MSP
	credit.UpdatedAt = timestamp
	credit.TransactionID = ctx.GetStub().GetTxID()

	key, err := ledgerKey(ctx, "credit", credit.ID)
	if err != nil {
		return err
	}

	return writeState(ctx, key, credit)
}
