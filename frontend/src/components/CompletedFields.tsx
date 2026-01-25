type CompletedFieldsProps = {
  completedFields: string[];
};

export default function CompletedFields({
  completedFields,
}: CompletedFieldsProps) {
  return (
    <div className="filled-fields">
      <h3>Completed Fields</h3>
      <ul>
        {completedFields.map((field: string) => (
          <li key={field}>{field}</li>
        ))}
      </ul>
    </div>
  );
}
