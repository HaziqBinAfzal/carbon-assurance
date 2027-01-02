package main

import (
	"fmt"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

const (
	CorporateMSP    = "Org1MSP"
	VerificationMSP = "Org2MSP"
)

func callerIdentity(
	ctx contractapi.TransactionContextInterface,
) (string, string, error) {
	identity := ctx.GetClientIdentity()

	msp, err := identity.GetMSPID()
	if err != nil {
		return "", "", err
	}

	id, err := identity.GetID()
	if err != nil {
		return "", "", err
	}

	if msp != CorporateMSP && msp != VerificationMSP {
		return "", "", fmt.Errorf("organization not authorized")
	}

	return id, msp, nil
}

func requireRole(
	ctx contractapi.TransactionContextInterface,
	expectedMSP string,
	expectedRole string,
) (string, error) {
	id, msp, err := callerIdentity(ctx)

	if err != nil {
		return "", err
	}

	if msp != expectedMSP {
		return "", fmt.Errorf("organization not authorized")
	}

	role, found, err := ctx.GetClientIdentity().
		GetAttributeValue("carbon.role")

	if err != nil {
		return "", err
	}

	if !found || role != expectedRole {
		return "", fmt.Errorf("required role: %s", expectedRole)
	}

	return id, nil
}

func requireOwner(
	ctx contractapi.TransactionContextInterface,
	credit *CarbonCredit,
) error {
	id, msp, err := callerIdentity(ctx)

	if err != nil {
		return err
	}

	if id != credit.OwnerID || msp != credit.OwnerMSP {
		return fmt.Errorf("caller is not the credit owner")
	}

	_, err = requireRole(ctx, CorporateMSP, "operator")
	return err
}
