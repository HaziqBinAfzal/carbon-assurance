package main

import (
	"encoding/json"
	"time"

	"github.com/hyperledger/fabric-contract-api-go/v2/contractapi"
)

func (c *CarbonContract) GetCreditHistory(
	ctx contractapi.TransactionContextInterface,
	creditID string,
) ([]CreditHistory, error) {
	if _, err := c.ReadCredit(ctx, creditID); err != nil {
		return nil, err
	}

	key, err := ledgerKey(
		ctx, "credit", normalizeIdentifier(creditID),
	)
	if err != nil {
		return nil, err
	}

	iterator, err := ctx.GetStub().GetHistoryForKey(key)
	if err != nil {
		return nil, err
	}
	defer iterator.Close()

	history := make([]CreditHistory, 0)

	for iterator.HasNext() {
		entry, err := iterator.Next()
		if err != nil {
			return nil, err
		}

		record := CreditHistory{
			TransactionID: entry.TxId,
			Timestamp: time.Unix(
				entry.Timestamp.Seconds,
				int64(entry.Timestamp.Nanos),
			).UTC().Format(time.RFC3339Nano),
			Deleted: entry.IsDelete,
		}

		if !entry.IsDelete {
			var credit CarbonCredit

			if err := json.Unmarshal(entry.Value, &credit); err != nil {
				return nil, err
			}

			record.Credit = &credit
		}

		history = append(history, record)
	}

	return history, nil
}
