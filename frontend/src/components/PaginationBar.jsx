import React from "react";

export default function PaginationBar({ page, pageSize, total, onPageChange }) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const start = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);

  return (
    <div className="pagination-bar">
      <div>
        Displaying{" "}
        <strong className="num">
          {start}-{end}
        </strong>{" "}
        of <strong className="num">{total}</strong> records
      </div>

      <div className="pagination-controls">
        <button className="btn" disabled={page <= 1} onClick={() => onPageChange(1)}>
          First
        </button>
        <button className="btn" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
          Prev
        </button>
        <span style={{ padding: "0 6px" }}>
          Page <strong className="num">{page}</strong> of{" "}
          <strong className="num">{totalPages}</strong>
        </span>
        <button
          className="btn"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
        >
          Next
        </button>
        <button
          className="btn"
          disabled={page >= totalPages}
          onClick={() => onPageChange(totalPages)}
        >
          Last
        </button>
      </div>
    </div>
  );
}
