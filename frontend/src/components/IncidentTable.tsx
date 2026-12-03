import Paper from "@mui/material/Paper";
import { Incident } from "../services/incidentService";
import TableContainer from "@mui/material/TableContainer";
import Table from "@mui/material/Table";
import TableHead from "@mui/material/TableHead";
import TableRow from "@mui/material/TableRow";
import TableCell from "@mui/material/TableCell";
import TableBody from "@mui/material/TableBody";
import TablePagination from "@mui/material/TablePagination";
import React from "react";
import CircularProgress from "@mui/material/CircularProgress";
import Box from "@mui/material/Box";
import { alpha, Theme } from "@mui/material/styles";
import { Typography } from "@mui/material";

interface TableProps {
  incidents: Incident[];
  page: number;
  pageSize: number;
  totalIncidents: number;
  onPageChange: (event: unknown, newPage: number) => void;
  loading: boolean;
  hoveredIncidentId: string | null;
  onHoverChange: (id: string | null) => void;
  setClickedIncidentId: (id: string | null) => void;
}

interface Column {
  id: keyof Incident;
  label: string;
  minWidth?: number;
  align?: "right" | "left";
}

const columns: Column[] = [
  { id: "full_address", label: "Location", minWidth: 200 },
  { id: "date_time", label: "Date" },
  { id: "charge_desc", label: "Charge" },
  { id: "injured", label: "Injured", align: "right" },
  { id: "killed", label: "Killed", align: "right" },
];

export const IncidentTable: React.FC<TableProps> = (props: TableProps) => {
  const {
    loading,
    incidents,
    page,
    totalIncidents,
    pageSize,
    onPageChange,
    hoveredIncidentId,
    onHoverChange,
    setClickedIncidentId,
  } = props;

  const handleChangePage = async (_: unknown, newPage: number) => {
    await onPageChange(_, newPage);
  };

  const emptyTable = (
    <TableRow sx={{ height: "100%" }}>
      <TableCell
        colSpan={5}
        sx={{
          height: "100%",
          borderBottom: "none",
        }}
      >
        <Box
          sx={{
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            height: "100%",
          }}
        >
          <Typography>No incidents match the filter criteria.</Typography>
        </Box>
      </TableCell>
    </TableRow>
  );

  const spinner = (
    <TableRow sx={{ height: "100%" }}>
      <TableCell
        colSpan={5}
        sx={{
          height: "100%",
          borderBottom: "none",
        }}
      >
        <Box
          sx={{
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            height: "100%",
          }}
        >
          <CircularProgress />
        </Box>
      </TableCell>
    </TableRow>
  );

  return (
    <Paper
      sx={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
      }}
    >
      <TableContainer sx={{ flex: 1, overflow: "auto" }}>
        <Table
          stickyHeader
          aria-label="sticky table"
          sx={{ height: loading ? "100%" : "auto" }}
        >
          <TableHead>
            <TableRow>
              {columns.map((column) => (
                <TableCell
                  key={column.id}
                  align={column.align}
                  sx={{ minWidth: column.minWidth }}
                >
                  {column.label}
                </TableCell>
              ))}
            </TableRow>
          </TableHead>
          <TableBody sx={loading ? { height: "100%" } : undefined}>
            {loading
              ? spinner
              : incidents.length === 0
                ? emptyTable
                : incidents?.map((row) => {
                    return (
                      <TableRow
                        key={row.report_id}
                        sx={(theme: Theme) => ({
                          backgroundColor:
                            hoveredIncidentId === row.report_id
                              ? theme.palette.action.hover
                              : alpha(theme.palette.common.white, 0.06),
                          cursor: "pointer",
                        })}
                        onMouseEnter={() => onHoverChange(row.report_id)}
                        onMouseLeave={() => onHoverChange(null)}
                        onClick={() => setClickedIncidentId(row.report_id)}
                      >
                        {columns.map((column) => {
                          const value = row[column.id];
                          return (
                            <TableCell key={column.id} align={column.align}>
                              {value}
                            </TableCell>
                          );
                        })}
                      </TableRow>
                    );
                  })}
          </TableBody>
        </Table>
      </TableContainer>
      <TablePagination
        rowsPerPageOptions={[]}
        component="div"
        count={totalIncidents}
        rowsPerPage={pageSize}
        page={page}
        onPageChange={handleChangePage}
        onRowsPerPageChange={() => {}}
      />
    </Paper>
  );
};
