import { useQuery } from '@tanstack/react-query'
import type { EnergyService, Scope } from '../api/contracts'

/**
 * Readings for the current selection, plus campus-wide context for comparison.
 *
 * `data` only ever holds the snapshot for the exact campus, building and period.
 * `campus` is a separate request for the whole campus, so comparisons stay available
 * while one building is selected. Neither stands in for the other. With no building
 * filter the two share a cache key, so nothing is requested twice.
 */
export function useReadings(service: EnergyService, scope: Scope) {
  const sites = useQuery({ queryKey: ['campuses'], queryFn: () => service.campuses() })
  const site = sites.data?.find((item) => item.id === scope.campus)
  const choices = [{ id: 'all', name: 'All buildings' }, ...(site?.buildings ?? [])]
  const selected = choices.find((item) => item.id === scope.building)
  const usable = !!site && !!selected
  const snapshot = (building: string) => ({
    queryKey: ['overview', { ...scope, building }] as const,
    queryFn: ({ queryKey }: { queryKey: readonly [string, Scope] }) =>
      service.overview(queryKey[1]),
    enabled: usable,
    // Never substitute another filter's snapshot, even within one campus.
    placeholderData: () => undefined,
  })
  const query = useQuery(snapshot(scope.building))
  const context = useQuery(snapshot('all'))
  const failed = sites.isError || query.isError
  // With a building selected, the comparison can fail while the selection is current.
  const uncompared = !failed && context.isError
  return {
    sites,
    site,
    choices,
    selected,
    data: usable && !query.isPlaceholderData ? query.data : undefined,
    campus: usable && !context.isPlaceholderData ? context.data : undefined,
    // Without a campus nothing is requested, so nothing is loading either.
    pending: sites.isPending || (usable && (query.isPending || query.isPlaceholderData)),
    updating: sites.isFetching || query.isFetching,
    failed,
    uncompared,
    comparing: context.isFetching,
    retry: () => void (sites.isError ? sites : uncompared ? context : query).refetch(),
  }
}
