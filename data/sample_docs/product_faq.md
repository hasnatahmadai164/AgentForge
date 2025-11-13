# Orbit Analytics FAQ

## What is Orbit?
Orbit is a self hosted analytics service that collects events over HTTP and stores them in Postgres. It ships as a single container.

## How do I reset my API token?
Open Settings, choose API Tokens and press Rotate. The old token stops working immediately, so update your clients first.

## What are the rate limits?
The free plan allows 100 requests per minute. The team plan allows 1,000 requests per minute. Enterprise limits are set in the contract.

## Does Orbit support single sign on?
SAML single sign on is available on the enterprise plan only. All plans support login with a password and a one time code.

## How long is data kept?
Raw events are kept for 90 days. Daily aggregates are kept for 3 years.
