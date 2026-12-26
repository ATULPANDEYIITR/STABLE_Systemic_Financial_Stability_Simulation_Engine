#include "stable/engine.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <utility>

namespace stable {
namespace {

void require_rate(double value, const char* field, double maximum = 1.0) {
    if (!std::isfinite(value) || value < 0.0 || value > maximum) {
        throw std::invalid_argument(
            std::string(field) + " must be between 0 and " + std::to_string(maximum)
        );
    }
}

void validate(
    const std::vector<Bank>& banks,
    const std::vector<std::vector<double>>& exposures,
    const Scenario& scenario
) {
    if (banks.size() < 2 || banks.size() > 50) {
        throw std::invalid_argument("network must contain between 2 and 50 institutions");
    }
    if (exposures.size() != banks.size()) {
        throw std::invalid_argument("exposure matrix dimension mismatch");
    }
    if (scenario.name.empty()) {
        throw std::invalid_argument("scenario name must not be empty");
    }
    require_rate(scenario.asset_loss_rate, "asset_loss_rate", 0.95);
    require_rate(scenario.funding_outflow_rate, "funding_outflow_rate", 0.95);
    require_rate(scenario.recovery_rate, "recovery_rate");
    require_rate(scenario.fire_sale_haircut, "fire_sale_haircut");
    require_rate(scenario.liquidity_facility_coverage, "liquidity_facility_coverage");
    require_rate(scenario.netting_effectiveness, "netting_effectiveness");

    std::unordered_set<std::string> ids;
    double aggregate_assets = 0.0;
    const double maximum_aggregate_assets =
        std::numeric_limits<double>::max() / 32.0;
    for (std::size_t i = 0; i < banks.size(); ++i) {
        const auto& bank = banks[i];
        if (bank.id.empty() || bank.name.empty() || !ids.insert(bank.id).second) {
            throw std::invalid_argument(
                "bank identifiers and names must be non-empty; ids must be unique"
            );
        }
        if (!std::isfinite(bank.total_assets) || bank.total_assets <= 0.0 ||
            !std::isfinite(bank.equity) || bank.equity <= 0.0 ||
            bank.equity > bank.total_assets ||
            !std::isfinite(bank.liquid_assets) || bank.liquid_assets < 0.0 ||
            bank.liquid_assets > bank.total_assets ||
            !std::isfinite(bank.market_sensitivity) ||
            bank.market_sensitivity < 0.0 || bank.market_sensitivity > 3.0) {
            throw std::invalid_argument("invalid bank balance-sheet values");
        }
        if (bank.total_assets > maximum_aggregate_assets - aggregate_assets) {
            throw std::invalid_argument(
                "aggregate total_assets exceeds the safe floating-point limit"
            );
        }
        aggregate_assets += bank.total_assets;
        if (exposures[i].size() != banks.size()) {
            throw std::invalid_argument("exposure matrix must be square");
        }
        double outgoing = 0.0;
        for (std::size_t j = 0; j < banks.size(); ++j) {
            const double exposure = exposures[i][j];
            if (!std::isfinite(exposure) || exposure < 0.0 ||
                (i == j && exposure != 0.0)) {
                throw std::invalid_argument(
                    "exposures must be finite and non-negative; self-exposures must be zero"
                );
            }
            outgoing += exposure;
        }
        if (outgoing > bank.total_assets + 1e-9) {
            throw std::invalid_argument(
                "interbank exposures cannot exceed lender total assets"
            );
        }
    }
}

}  // namespace

Result run_stress_test(
    const std::vector<Bank>& banks,
    const std::vector<std::vector<double>>& exposures,
    const Scenario& scenario
) {
    validate(banks, exposures, scenario);
    const std::size_t count = banks.size();

    std::vector<double> equity(count);
    std::vector<double> direct(count, 0.0);
    std::vector<double> market(count, 0.0);
    std::vector<double> fire_sale(count, 0.0);
    std::vector<double> facility_support(count, 0.0);
    std::vector<double> gross_shortfall(count, 0.0);
    std::vector<double> uncovered_shortfall(count, 0.0);
    std::vector<double> contagion(count, 0.0);
    std::vector<bool> failed(count, false);
    std::vector<std::optional<int>> failure_round(count);

    double total_assets = 0.0;
    double defaulted_assets = 0.0;

    for (std::size_t i = 0; i < count; ++i) {
        const auto& bank = banks[i];
        market[i] = bank.total_assets * scenario.asset_loss_rate *
                    bank.market_sensitivity;
        const double funding_outflow =
            bank.total_assets * scenario.funding_outflow_rate;
        gross_shortfall[i] =
            std::max(0.0, funding_outflow - bank.liquid_assets);
        facility_support[i] =
            gross_shortfall[i] * scenario.liquidity_facility_coverage;
        uncovered_shortfall[i] = gross_shortfall[i] - facility_support[i];
        fire_sale[i] = uncovered_shortfall[i] * scenario.fire_sale_haircut;
        direct[i] = market[i] + fire_sale[i];
        equity[i] = bank.equity - direct[i];
        total_assets += bank.total_assets;

        if (equity[i] <= 1e-12) {
            failed[i] = true;
            failure_round[i] = 0;
            defaulted_assets += bank.total_assets;
        }
    }

    std::vector<std::size_t> wave;
    for (std::size_t i = 0; i < count; ++i) {
        if (failed[i]) {
            wave.push_back(i);
        }
    }

    int rounds = 0;
    double netting_benefit = 0.0;
    while (!wave.empty()) {
        std::vector<std::size_t> next_wave;
        bool round_has_transmission = false;

        for (std::size_t lender = 0; lender < count; ++lender) {
            const bool lender_already_failed = failed[lender];
            double newly_triggered_loss = 0.0;
            for (const auto borrower : wave) {
                const double gross_exposure = exposures[lender][borrower];
                const double reciprocal_exposure = exposures[borrower][lender];
                const double nettable_exposure =
                    std::min(gross_exposure, reciprocal_exposure);
                const double effective_exposure =
                    gross_exposure -
                    scenario.netting_effectiveness * nettable_exposure;
                newly_triggered_loss +=
                    effective_exposure * (1.0 - scenario.recovery_rate);
                netting_benefit +=
                    scenario.netting_effectiveness * nettable_exposure *
                    (1.0 - scenario.recovery_rate);
            }

            if (newly_triggered_loss > 0.0) {
                round_has_transmission = true;
                contagion[lender] += newly_triggered_loss;
                equity[lender] -= newly_triggered_loss;
                if (!lender_already_failed && equity[lender] <= 1e-12) {
                    next_wave.push_back(lender);
                }
            }
        }

        if (round_has_transmission) {
            ++rounds;
        }
        for (const auto index : next_wave) {
            failed[index] = true;
            failure_round[index] = rounds;
            defaulted_assets += banks[index].total_assets;
        }
        wave = std::move(next_wave);
    }

    Result result;
    result.institution_count = count;
    result.defaulted_asset_share = defaulted_assets / total_assets;
    result.contagion_rounds = rounds;
    result.netting_benefit = netting_benefit;

    for (std::size_t i = 0; i < count; ++i) {
        result.total_system_losses += direct[i] + contagion[i];
        result.total_market_losses += market[i];
        result.total_fire_sale_losses += fire_sale[i];
        result.gross_liquidity_shortfall += gross_shortfall[i];
        result.liquidity_facility_support += facility_support[i];
        if (failed[i]) {
            ++result.defaulted_institutions;
        }
        result.institutions.push_back({
            banks[i].id,
            banks[i].name,
            direct[i],
            market[i],
            fire_sale[i],
            facility_support[i],
            contagion[i],
            equity[i],
            gross_shortfall[i],
            uncovered_shortfall[i],
            failed[i],
            failure_round[i],
        });
    }

    result.system_loss_to_assets = result.total_system_losses / total_assets;
    return result;
}

}  // namespace stable
